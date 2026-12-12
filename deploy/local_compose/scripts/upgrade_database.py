"""Database checks and offline operations for the local 0.5.4 migration."""

import hashlib
import re
import subprocess
import time
from pathlib import Path

SQL = Path(__file__).resolve().parents[2] / "database/sql"
ROLES = ("provider", "consumer")
INVENTORY = ("edc_asset", "edc_policydefinitions", "edc_contract_definitions", "edc_business_partner_group")
HISTORY = ("edc_contract_agreement", "edc_contract_negotiation", "edc_transfer_process")
VERSIONS = "1.0.0,1.1.0,1.2.0,1.3.0,1.4.0,1.5.0,1.6.0,1.6.1,1.6.2"
ISSUANCE = "http://issuerservice:8082/api/issuance"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def docker(*args, **kwargs):
    # Do not echo inspect results, database rows or credentials on errors.
    result = subprocess.run(["docker", *args], check=True, stdout=subprocess.PIPE, **kwargs)
    return result.stdout.decode().strip()


class Database:
    def __init__(self, container, admin, bpn):
        self.container, self.admin, self.bpn = container, admin, bpn
        self.did = "did:web:issuer-did:" + bpn

    def wait(self):
        for _ in range(90):
            if (
                subprocess.run(
                    [
                        "docker",
                        "exec",
                        self.container,
                        "pg_isready",
                        "-h",
                        "127.0.0.1",
                        "-U",
                        self.admin,
                        "-d",
                        "postgres",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                ).returncode
                == 0
            ):
                return
            time.sleep(1)
        raise RuntimeError("PostgreSQL did not become ready")

    def sql(self, db, query, *variables):
        return docker(
            "exec",
            "-i",
            self.container,
            "psql",
            "-XAtq",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            self.admin,
            "-d",
            db,
            *variables,
            input=query.encode(),
        )

    def endpoint(self):
        return self.sql(
            "issuer",
            """
            SELECT item->>'serviceEndpoint' FROM public.did_resources d
            CROSS JOIN LATERAL json_array_elements(d.did_document->'service') AS item
            WHERE d.did=:'did' AND d.participant_context_id=:'bpn'
              AND item->>'id'=d.did || '#credential-service' AND item->>'type'='IssuerService';
        """,
            "-v",
            "did=" + self.did,
            "-v",
            "bpn=" + self.bpn,
        )

    def issuance_url(self, version):
        return f"{ISSUANCE}/{version}/participants/{self.bpn}"

    def migrations(self, db, schema="public"):
        return self.sql(
            db,
            f"""
            SELECT string_agg(CASE WHEN success THEN version ELSE 'failed' END,
                              ',' ORDER BY installed_rank) FROM {schema}.flyway_schema_history;
        """,
        )

    def wallet(self, role):
        db = role + "_wallet"
        rows = self.sql(
            db,
            """
            SELECT id, vc_state, encode(sha256(convert_to(raw_vc, 'UTF8')), 'hex')
            FROM public.credential_resource ORDER BY id;
        """,
        )
        require(
            rows and all(re.fullmatch(r"[^|]+\|500\|[a-f0-9]{64}", row) for row in rows.splitlines()),
            f"{role} needs an onboarded wallet with all credentials ISSUED",
        )
        urls = self.sql(
            db,
            """
            SELECT DISTINCT coalesce(entry->>'statusListCredential', 'missing')
            FROM public.credential_resource
            LEFT JOIN LATERAL
                 jsonb_array_elements(verifiable_credential::jsonb->'credentialStatus') entry ON true
            ORDER BY 1;
        """,
        ).splitlines()
        require(
            urls and all(re.fullmatch(r"http://issuer-did/statuslist/[a-zA-Z0-9-]+", url) for url in urls),
            f"Unexpected {role} status list address",
        )
        return {"count": len(rows.splitlines()), "sha256": hashlib.sha256(rows.encode()).hexdigest(), "urls": urls}

    def snapshot(self, role, schema="public"):
        db = role + "_edc"
        require(
            self.migrations(db, schema) == VERSIONS + ",1.7.0,1.8.0,1.9.0",
            f"{db} is not a successful EDC 0.13.0 installation",
        )
        # Only digests leave PostgreSQL. Include the 0.13-only fields in the
        # history fingerprints and preserve the original Flyway rows verbatim.
        tables = INVENTORY + HISTORY + ("flyway_schema_history",)
        query = " UNION ALL ".join(
            f"""
            SELECT '{table}', count(*), encode(sha256(convert_to(coalesce(
              string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex')
            FROM (SELECT encode(sha256(convert_to(row_to_json(t)::text, 'UTF8')), 'hex') AS digest
                  FROM {schema}.{table} t) entries
        """
            for table in tables
        )
        result = self.sql(db, query + ";")
        return {
            key: [int(count), digest] for key, count, digest in (line.split("|") for line in result.splitlines())
        }

    def check(self):
        require(
            self.sql("postgres", "SHOW server_version_num;")[:2] == "16",
            "This workflow requires local PostgreSQL 16",
        )
        endpoint = self.endpoint()
        require(
            endpoint in (self.issuance_url("v1alpha"), self.issuance_url("v1beta")),
            "Missing, duplicate or nonstandard issuer endpoint",
        )
        print("Issuer endpoint:", "v1alpha -> v1beta" if "/v1alpha/" in endpoint else "already v1beta")
        snapshots = {}
        for role in ROLES:
            db = role + "_edc"
            require(
                self.sql(
                    db,
                    """
                SELECT pg_get_userbyid(datdba) FROM pg_database
                WHERE datname=current_database() AND to_regnamespace('txb_054') IS NULL
                  AND to_regclass('public.edc_federated_catalog') IS NULL;
            """,
                )
                == db,
                f"Unexpected owner or schema in {db}",
            )
            data = self.snapshot(role)
            wallet = self.wallet(role)
            snapshots[role] = {"data": data, "wallet": wallet}
            print(
                f"{role} has {wallet['count']} issued credentials and "
                f"{sum(data[name][0] for name in INVENTORY)} inventory rows. "
                f"Archive includes {data['edc_contract_agreement'][0]} agreement rows and "
                f"{data['edc_transfer_process'][0]} transfer rows."
            )
        return snapshots

    def prepare(self):
        self.sql(
            "issuer",
            (SQL / "upgrade-issuer-endpoint.sql").read_text(),
            "-v",
            "issuer_did=" + self.did,
            "-v",
            "issuer_context=" + self.bpn,
            "-v",
            "issuance_url=" + ISSUANCE,
        )
        require(self.endpoint() == self.issuance_url("v1beta"), "Issuer endpoint migration failed")
        for role in ROLES:
            self.sql(role + "_edc", (SQL / "archive-edc-013.sql").read_text())

    def import_inventory(self):
        for role in ROLES:
            self.sql(role + "_edc", (SQL / "import-edc-inventory.sql").read_text())

    def verify(self, baseline):
        require(self.endpoint() == self.issuance_url("v1beta"), "Issuer endpoint changed")
        for role in ROLES:
            db = role + "_edc"
            require(self.migrations(db) == VERSIONS, f"Wrong target migrations in {db}")
            require(
                self.snapshot(role, "txb_054") == baseline[role]["data"], f"Archived records changed for {role}"
            )
            require(self.wallet(role) == baseline[role]["wallet"], f"Wallet changed for {role}")
            require(
                self.sql(
                    db,
                    """
                SELECT to_regclass('public.edc_federated_catalog') IS NOT NULL AND
                       NOT has_schema_privilege(current_database(), 'txb_054', 'USAGE');
            """,
                )
                == "t",
                f"Missing cache or accessible archive for {role}",
            )
            for table in INVENTORY:
                require(
                    self.sql(
                        db,
                        f"""
                    SELECT NOT EXISTS (SELECT to_jsonb(src) FROM txb_054.{table} src
                                       EXCEPT ALL SELECT to_jsonb(dst) FROM public.{table} dst);
                """,
                    )
                    == "t",
                    f"Missing or changed {role} inventory in {table}",
                )
            print(f"{role}: verified Flyway 1.6.2, catalog cache, inventory, archive and credentials")
