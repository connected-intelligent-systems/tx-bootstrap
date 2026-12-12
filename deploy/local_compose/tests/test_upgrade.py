"""Offline regression tests for the local migration's safety checks."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

LOCAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL / "scripts"))

import upgrade  # noqa: E402
from upgrade_database import Database  # noqa: E402


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.text = (LOCAL / "local.env.example").read_text()
        self.db = Database("test", "user", "BPNL00000003CRHK")

    def test_scoped_target_keeps_settings_and_uses_release_images(self):
        source = self.text + "\nTRACTUSX_EDC_TAG=0.13.0\nMY_SETTING='example value'\n"
        for tunnel in (False, True):
            rendered = upgrade.target_env(source, "demo-v060", tunnel)
            config = upgrade.environment(rendered)
            self.assertEqual(config["COMPOSE_PROJECT_PREFIX"], "demo-v060")
            self.assertEqual(config["TX_BOOTSTRAP_PUBLIC_NETWORK"], "demo-v060-public")
            self.assertEqual(config["TX_BOOTSTRAP_TUNNEL"], str(int(tunnel)))
            self.assertIn("MY_SETTING='example value'", rendered)
            self.assertIn("EDC_CONTROLPLANE_IMAGE=demo-v060:edc-controlplane", rendered)
            self.assertNotIn("TRACTUSX_EDC_TAG=", rendered)
            self.assertEqual(rendered, upgrade.target_env(rendered, "demo-v060", tunnel))

    def test_unsafe_or_ambiguous_source_settings(self):
        for text in (
            self.text + "\nCOMPOSE_PROJECT_PREFIX=other\n",
            self.text.replace("tx-bootstrap\n", "$(whoami)\n"),
            self.text.replace("127.0.0.1", "0.0.0.0"),
            self.text.replace("ISSUER_DID_HOST=issuer-did", "ISSUER_DID_HOST=other"),
        ):
            with self.assertRaises(RuntimeError):
                upgrade.environment(text)

    def test_old_release_recovery_settings(self):
        recovery = upgrade.source_env(self.text, True)
        self.assertIn("TRACTUSX_EDC_TAG=0.13.0", recovery)
        self.assertIn("ISSUERSERVICE_TAG=0.4.1", recovery)
        self.assertIn("IDENTITYHUB_TAG=0.4.1", recovery)
        self.assertIn("TX_BOOTSTRAP_TUNNEL=1", recovery)
        self.assertNotIn("EDC_CONTROLPLANE_IMAGE=", recovery)

    def test_tunnel_migration_uses_a_separate_key_path(self):
        path = Path("/tmp/isolated migration")
        rendered = upgrade.target_env(self.text, "demo-v060", True, path)
        self.assertIn(
            "TX_BOOTSTRAP_TUNNEL_AUTHKEY_FILE='/tmp/isolated migration/secrets/tailnet-authkey'", rendered
        )

    def test_source_and_target_volumes_disjoint(self):
        for tunnel in (False, True):
            src = upgrade.volumes("demo", tunnel)
            dst = upgrade.volumes("demo-v060", tunnel)
            self.assertFalse(src.keys() & dst.keys())
            self.assertEqual(set(src.values()), set(dst.values()))
            self.assertEqual(len(src), 14 if tunnel else 9)

    def test_wallet_failure_and_unexpected_status_list_stop_upgrade(self):
        for row in ("", "one|-100|" + "a" * 64, "one|600|" + "a" * 64, "one|500|"):
            self.db.sql = Mock(return_value=row)
            with self.assertRaisesRegex(RuntimeError, "ISSUED"):
                self.db.wallet("provider")
        self.db.sql = Mock(side_effect=["one|500|" + "a" * 64, "http://other/statuslist/id"])
        with self.assertRaisesRegex(RuntimeError, "address"):
            self.db.wallet("consumer")

    def test_unsupported_schema_stops_before_archival(self):
        self.db.sql = Mock(return_value="1.6.2,1.9.0")
        with self.assertRaisesRegex(RuntimeError, "0.13.0"):
            self.db.snapshot("provider")
        self.db.sql.assert_called_once()

    @patch("upgrade.docker")
    def test_check_published_identity_from_peer(self, docker):
        for tunnel in (False, True):
            host = "bpnl00000003azqp.tunnel.test" if tunnel else "consumer-did"
            did = f"did:web:{host}:BPNL00000003AZQP"
            items = {
                ("consumer", "controlplane"): {"Config": {"Env": ["EDC_IAM_ISSUER_ID=" + did]}},
                ("provider", "identityhub"): {"Id": "provider-wallet"},
            }
            docker.return_value = '{"id":"' + did + '","verificationMethod":[{"type":"test"}]}'
            upgrade.check_participant_did(items, "consumer", tunnel)
            self.assertEqual(docker.call_args.args[1], "provider-wallet")
            self.assertEqual(docker.call_args.args[-1], f"http://{host}/BPNL00000003AZQP/did.json")

    @patch("upgrade.docker")
    def test_unclean_shutdown_aborts_before_stopping_postgres(self, docker):
        docker.return_value = '[{"State":{"Running":false, "ExitCode":137}}]'
        items = {
            (role, "service"): {"Id": role, "State": {"Running": True}}
            for role in ("provider", "local-infrastructure")
        }
        with self.assertRaisesRegex(RuntimeError, "stop cleanly"):
            upgrade.stop(items)
        self.assertEqual([c.args[-1] for c in docker.call_args_list if c.args[0] == "stop"], ["provider"])

    @patch("upgrade.stop")
    @patch("upgrade.validate_volumes")
    def test_damaged_backup_prevents_rollback(self, validate, stop):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            name = "demo-local-infrastructure_postgres-data.tar"
            (path / name).write_bytes(b"damaged")
            (path / "checksums.json").write_text('{"' + name + '":"invalid"}')
            meta = {"source": "demo", "target": "demo-v060", "phase": "verified", "id": "test", "tunnel": False}
            with self.assertRaisesRegex(RuntimeError, "checksum"):
                upgrade.rollback(path, meta)
            self.assertTrue(validate.called)
            stop.assert_not_called()

    @patch("upgrade.docker")
    def test_reject_foreign_target_volume(self, docker):
        docker.return_value = """[{"Name":"demo-provider_data", "Labels":{
            "com.docker.compose.project":"demo-provider", "com.docker.compose.volume":"data",
            "tx-bootstrap.upgrade":"different-run"}, "Driver":"local"}]"""
        with self.assertRaisesRegex(RuntimeError, "owner"):
            upgrade.validate_volumes("demo", {"demo-provider_data": ("provider", "data")}, "this-run")

    @patch("upgrade.docker")
    def test_stop_wallets_before_issuer_and_database(self, docker):
        docker.return_value = '[{"State":{"Running":false, "ExitCode":0}}]'
        items = {
            (role, "service"): {"Id": role, "State": {"Running": True}}
            for role in ("operator", "local-infrastructure", "provider", "consumer", "tunnel")
        }
        upgrade.stop(items)
        stopped = [c.args[-1] for c in docker.call_args_list if c.args[0] == "stop"]
        self.assertEqual(stopped, ["consumer", "provider", "tunnel", "operator", "local-infrastructure"])
        docker.assert_any_call("stop", "--signal", "SIGTERM", "--timeout", "60", "tunnel")


if __name__ == "__main__":
    unittest.main()
