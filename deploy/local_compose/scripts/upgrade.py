"""Copy a standard local Compose v0.5.4 stack to a separate v0.6.0 project."""

import argparse
import hashlib
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from upgrade_database import ROLES, Database, docker, require

LOCAL = Path(__file__).resolve().parents[1]
ROOT = LOCAL.parents[1]
POSTGRES = "postgres:16.16"
TAR_IMAGE = "alpine:3.24"
PROJECT = "com.docker.compose.project"
SERVICE = "com.docker.compose.service"
OWNER = "tx-bootstrap.upgrade"
DOMAINS = ("consumer", "provider", "tunnel", "operator", "local-infrastructure")
IMAGES = {
    "OPERATOR_CONSOLE_IMAGE": "operator-console",
    "OPERATOR_ONBOARDING_SERVICE_IMAGE": "operator-onboarding-service",
    "PARTICIPANT_INIT_IMAGE": "participant-init",
    "PARTICIPANT_PORTAL_BACKEND_IMAGE": "participant-portal-backend",
    "FEDERATED_CATALOG_IMAGE": "federated-catalog",
    "EDC_CONTROLPLANE_IMAGE": "edc-controlplane",
    "EDC_DATAPLANE_IMAGE": "edc-dataplane-base",
}


def environment(text):
    """The local scripts use trusted shell env files. Read only literal routing keys here."""
    result = {}
    for key in (
        "COMPOSE_PROJECT_PREFIX",
        "POSTGRES_USER",
        "BPN_ISSUER",
        "ISSUER_DID_HOST",
        "TX_BOOTSTRAP_TUNNEL",
        "OPERATOR_HTTP_BIND",
        "PUBLIC_HTTP_BIND",
        "ISSUER_PUBLIC_HTTP_BIND",
        "INTERNAL_HTTP_BIND",
        "TX_BOOTSTRAP_PUBLIC_NETWORK",
    ):
        matches = re.findall(rf"^{key}=(.*)$", text, re.M)
        if matches:
            value = shlex.split(matches[0], comments=True)
            require(
                len(matches) == len(value) == 1 and re.fullmatch(r"[a-zA-Z0-9._-]+", value[0]),
                f"Expected a single literal {key}",
            )
            result[key] = value[0]
    require(
        re.fullmatch(r"[a-z0-9][a-z0-9_-]*", result.get("COMPOSE_PROJECT_PREFIX", "")),
        "Specify a local.env file with an explicit COMPOSE_PROJECT_PREFIX",
    )
    require(
        result.get("ISSUER_DID_HOST") == "issuer-did" and "BPN_ISSUER" in result,
        "Expected the local Compose issuer",
    )
    require(
        all(v == "127.0.0.1" for k, v in result.items() if k.endswith("_BIND")),
        "The local migration requires loopback bindings",
    )
    return result


def replace_settings(text, changes, remove=()):
    keys = set(changes) | set(remove)
    lines = [line for line in text.splitlines() if line.partition("=")[0] not in keys]
    return "\n".join([*(f"{key}={value}" for key, value in changes.items()), *lines]) + "\n"


def source_env(text, tunnel):
    if re.search(r"^TRACTUSX_EDC_TAG=", text, re.M):
        return replace_settings(text, {"TX_BOOTSTRAP_TUNNEL": str(int(tunnel))})
    # A default invocation reads the new checkout's example. Keep the correct
    # legacy component pins for isolated recovery with the previous checkout.
    return replace_settings(
        text,
        {
            "TRACTUSX_EDC_TAG": "0.13.0",
            "IDENTITYHUB_TAG": "0.4.1",
            "ISSUERSERVICE_TAG": "0.4.1",
            "BDRS_TAG": "0.6.0",
            "TX_BOOTSTRAP_TUNNEL": str(int(tunnel)),
        },
        ("EDC_CONTROLPLANE_IMAGE", "EDC_DATAPLANE_IMAGE"),
    )


def target_env(text, target, tunnel, directory=None):
    public = target + "-public"
    changes = {
        "COMPOSE_PROJECT_PREFIX": target,
        "TX_BOOTSTRAP_PUBLIC_NETWORK": public,
        "OPERATOR_EDGE_NETWORK": public,
        "PARTICIPANT_PUBLIC_NETWORK": public,
        "TX_BOOTSTRAP_TUNNEL": str(int(tunnel)),
        "PARTICIPANT_COMPOSE_REF": "../../compose/participant.compose.yaml",
        "OPERATOR_COMPOSE_REF": "../../compose/operator.compose.yaml",
        "IDENTITYHUB_TAG": "0.5.0",
        "ISSUERSERVICE_TAG": "0.5.0",
        "BDRS_TAG": "0.7.0",
        **{key: f"{target}:{name}" for key, name in IMAGES.items()},
    }
    if tunnel and directory:
        # A restored tunnel uses its own persisted node identity. Never reuse
        # the previous checkout's single-use enrollment key.
        changes["TX_BOOTSTRAP_TUNNEL_AUTHKEY_FILE"] = shlex.quote(str(directory / "secrets/tailnet-authkey"))
    return replace_settings(text, changes, ("TRACTUSX_EDC_TAG",))


def containers(prefix):
    items = {}
    for domain in DOMAINS:
        project = prefix + "-" + domain
        ids = docker("ps", "-aq", "--filter", f"label={PROJECT}={project}").splitlines()
        if ids:
            for info in json.loads(docker("inspect", *ids)):
                labels = info["Config"]["Labels"]
                key = (domain, labels[SERVICE])
                require(
                    labels[PROJECT] == project and key not in items, f"Unexpected or duplicate container for {key}"
                )
                items[key] = info
    return items


def volumes(prefix, tunnel):
    result = {
        "local-infrastructure": ["postgres-data"],
        "operator": ["operator-vault-bootstrap", "operator-vault-data"],
        **{
            role: ["participant-vault-bootstrap", "participant-vault-data", "federated-catalog-data"]
            for role in ROLES
        },
    }
    if tunnel:
        result["consumer"].append("tailnet-state")
        result["tunnel"] = ["headscale-data", "headscale-socket", "tunnel-bootstrap", "tunnel-node-state"]
    return {f"{prefix}-{role}_{name}": (role, name) for role, names in result.items() for name in names}


def validate_volumes(prefix, expected, owner=None):
    for vol in json.loads(docker("volume", "inspect", *expected)):
        name, labels = vol["Name"], vol["Labels"] or {}
        role, short = expected[name]
        require(
            labels.get(PROJECT) == f"{prefix}-{role}"
            and labels.get("com.docker.compose.volume") == short
            and vol["Driver"] == "local"
            and not vol.get("Options")
            and (owner is None or labels.get(OWNER) == owner),
            f"Unexpected volume owner for {name}",
        )


def stop(items):
    # Shut wallets down before the issuer, then flush PostgreSQL last.
    for domain in DOMAINS:
        ids = [item["Id"] for (role, _), item in items.items() if role == domain and item["State"]["Running"]]
        if ids:
            # The tunnel router wraps NGINX in a script that traps TERM.
            # Its image's default QUIT signal leaves the wrapper running.
            signals = ["--signal", "SIGTERM"] if domain == "tunnel" else []
            docker("stop", *signals, "--timeout", "60", *ids)
            for info in json.loads(docker("inspect", *ids)):
                require(
                    not info["State"]["Running"] and info["State"]["ExitCode"] != 137,
                    "Container failed to stop cleanly. Inspect the source before retrying.",
                )


def build_images(target, log):
    for tag in IMAGES.values():
        app = {"participant-portal-backend": "participant-portal", "edc-dataplane-base": "edc-dataplane"}.get(
            tag, tag
        )
        path = ROOT / "apps" / app
        context = ROOT if app.startswith("operator-") or app == "participant-portal" else path
        flags = ["--target", "base"] if app == "edc-dataplane" else []
        subprocess.run(
            ["docker", "build", *flags, "-t", f"{target}:{tag}", "-f", path / "Dockerfile", context],
            check=True,
            stdout=log,
            stderr=log,
        )
    for image in (POSTGRES, TAR_IMAGE):
        if not docker("image", "ls", "-q", image):
            docker("pull", image)


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup(source, target, state, meta):
    sums = {}
    for name in volumes(source, meta["tunnel"]):
        require(not docker("ps", "-q", "--filter", "volume=" + name), f"{name} still in use")
        path = state / (name + ".tar")
        with path.open("xb") as archive:
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--network",
                    "none",
                    "--mount",
                    f"type=volume,source={name},target=/data,readonly",
                    TAR_IMAGE,
                    "tar",
                    "-C",
                    "/data",
                    "-cf",
                    "-",
                    ".",
                ],
                stdout=archive,
                check=True,
            )
        sums[path.name] = checksum(path)
    (state / "checksums.json").write_text(json.dumps(sums, indent=2))
    for name, (domain, short) in volumes(target, meta["tunnel"]).items():
        docker(
            "volume",
            "create",
            "--label",
            f"{PROJECT}={target}-{domain}",
            "--label",
            "com.docker.compose.volume=" + short,
            "--label",
            OWNER + "=" + meta["id"],
            name,
        )
        validate_volumes(target, {name: (domain, short)}, meta["id"])
        # The Headscale socket is transient and recreated by the running service.
        if short == "headscale-socket":
            continue
        path = state / (f"{source}-{domain}_{short}.tar")
        require(checksum(path) == sums[path.name], "Backup checksum mismatch")
        with path.open("rb") as archive:
            docker(
                "run",
                "--rm",
                "-i",
                "--network",
                "none",
                "--mount",
                f"type=volume,source={name},target=/data",
                TAR_IMAGE,
                "tar",
                "-C",
                "/data",
                "-xpf",
                "-",
                stdin=archive,
            )


@contextmanager
def isolated_postgres(admin, bpn, volume=None):
    args = (
        ["--mount", f"type=volume,source={volume},target=/var/lib/postgresql/data"]
        if volume
        else ["--tmpfs", "/var/lib/postgresql/data", "-e", "POSTGRES_PASSWORD=" + secrets.token_hex(24)]
    )
    cid = docker("run", "--rm", "-d", "--network", "none", "-e", "POSTGRES_USER=" + admin, *args, POSTGRES)
    try:
        db = Database(cid, admin, bpn)
        db.wait()
        yield db
    finally:
        docker("stop", "--timeout", "60", cid)


def rehearse(source):
    # Use a private, networkless PostgreSQL instance. No DDL runs on the source.
    with isolated_postgres(source.admin, source.bpn) as scratch:
        for name in ("provider_edc", "consumer_edc", "issuer"):
            scratch.sql("postgres", f"CREATE ROLE {name}; CREATE DATABASE {name} OWNER {name};")
            options = ["-t", "public.did_resources"] if name == "issuer" else []
            with tempfile.TemporaryFile() as dump:
                subprocess.run(
                    [
                        "docker",
                        "exec",
                        source.container,
                        "pg_dump",
                        "-U",
                        source.admin,
                        "-Fc",
                        "--no-acl",
                        *options,
                        name,
                    ],
                    stdout=dump,
                    check=True,
                )
                dump.seek(0)
                docker(
                    "exec",
                    "-i",
                    scratch.container,
                    "pg_restore",
                    "-U",
                    source.admin,
                    "--no-owner",
                    "--no-acl",
                    "--exit-on-error",
                    "-d",
                    name,
                    stdin=dump,
                )
        scratch.prepare()
        for role in ROLES:
            scratch.snapshot(role, "txb_054")
    print("Rehearsed issuer update and connector archival on disposable copies. Source unchanged.")


def database(items, settings):
    pg = items.get(("local-infrastructure", "postgres"))
    require(pg and pg["State"]["Running"], "Start the selected local PostgreSQL service first")
    return Database(pg["Id"], settings.get("POSTGRES_USER", "user"), settings["BPN_ISSUER"])


def check_source(items, source, settings):
    tunnel = ("consumer", "tailnet") in items
    require(tunnel == any(role == "tunnel" for role, _ in items), "Incomplete local tunnel deployment")
    expected = volumes(source, tunnel)
    validate_volumes(source, expected)
    # Postgres and Vault also declare anonymous scratch volumes on the
    # provisioners and Vault log directories. Never ignore a data mount.
    mounted = set()
    for (_, service), item in items.items():
        for mount in item["Mounts"]:
            if mount["Type"] != "volume":
                continue
            path = mount["Destination"]
            if re.fullmatch("[a-f0-9]{64}", mount["Name"]) and (
                (service.endswith("db-provisioner") and path == "/var/lib/postgresql/data")
                or (service.endswith("vault-init") and path in ("/vault/logs", "/vault/file"))
                or (service == "vault" and path == "/vault/logs")
            ):
                continue
            mounted.add(mount["Name"])
    require(mounted == set(expected), "Unexpected volume layout in the source projects")
    for role in ROLES:
        for service in ("controlplane", "dataplane", "identityhub"):
            info = items.get((role, service))
            require(info, f"Missing {role} {service}")
            config = info["Config"]
            db = role + ("_wallet" if service == "identityhub" else "_edc")
            require(
                f"EDC_DATASOURCE_DEFAULT_URL=jdbc:postgresql://postgres:5432/{db}" in config["Env"],
                f"Unexpected datasource for {role} {service}",
            )
            if service != "identityhub":
                require(
                    config["Image"].split("@")[0].endswith(":0.13.0"),
                    f"Expected the standard 0.13.0 {service} image",
                )
    require(("operator", "issuerservice") in items, "Missing local issuer")
    db = database(items, settings)
    return db, tunnel, db.check()


def clean_env(env_file):
    # Avoid an exported build, routing or database override selecting another stack.
    keep = ("PATH", "HOME", "USER", "TMPDIR", "XDG_RUNTIME_DIR", "SSH_AUTH_SOCK")
    return {
        **{k: v for k, v in os.environ.items() if k in keep or k.startswith("DOCKER_")},
        "TX_BOOTSTRAP_ENV_FILE": str(env_file),
    }


def check_plan(items, text, target, tunnel):
    """Render the new projects before stopping any service. Reject surprises."""
    known = set()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "target.env"
        path.write_text(target_env(text, target, tunnel))
        for domain in DOMAINS:
            if domain == "tunnel" and not tunnel:
                continue
            env = clean_env(path)
            file = LOCAL / ("" if domain == "local-infrastructure" else domain) / "compose.yaml"
            if domain == "consumer" and tunnel:
                file = file.with_name("tunnel.compose.yaml")
                env.update(
                    PARTICIPANT_PUBLIC_NETWORK=target + "-consumer-edge",
                    PARTICIPANT_PUBLIC_NETWORK_EXTERNAL="false",
                    TAILNET_AUTHKEY_FILE=str(LOCAL / "consumer/secrets/tailnet-authkey"),
                )
            cfg = json.loads(
                docker(
                    "compose",
                    "--env-file",
                    path,
                    "-f",
                    file,
                    "--profile",
                    "tunnel",
                    "config",
                    "--format",
                    "json",
                    env=env,
                )
            )
            require(cfg["name"] == f"{target}-{domain}", "Unexpected target project")
            for network in cfg["networks"].values():
                require(network["name"].startswith(target + "-"), "Expected isolated target networks")
            for volume in cfg.get("volumes", {}).values():
                require(volume["name"] in volumes(target, tunnel), "Unexpected target volume")
            for name, service in cfg["services"].items():
                known.add((domain, name))
                require(
                    all(port.get("host_ip") == "127.0.0.1" for port in service.get("ports", [])),
                    "Non-loopback target port",
                )
                if (domain, name) in items:
                    old = items[domain, name]["Config"]["Env"]
                    for key, value in service.get("environment", {}).items():
                        if key in (
                            "POSTGRES_PASSWORD",
                            "EDC_DATASOURCE_DEFAULT_URL",
                            "EDC_DATASOURCE_DEFAULT_USER",
                            "EDC_DATASOURCE_DEFAULT_PASSWORD",
                            "VAULT_TOKEN",
                            "PARTICIPANT_BPN",
                            "EDC_IAM_ISSUER_ID",
                        ):
                            require(f"{key}={value}" in old, f"Source mismatch for {domain} {name} {key}")
    require(set(items) <= known, "Unexpected services in source project")
    require(not containers(target), "The target project already exists")
    existing = set(docker("volume", "ls", "--format", "{{.Name}}").splitlines())
    require(not existing.intersection(volumes(target, tunnel)), "Target volumes already exist")
    for network in docker("network", "ls", "--format", "{{.Name}}").splitlines():
        if network.startswith(target + "-"):
            info = json.loads(docker("network", "inspect", network))[0]
            require(not info["Containers"], f"Target network {network} is in use")


def check_participant_did(items, role, tunnel):
    """Wait for the peer's public route, including restored Headscale enrollment."""
    host = role + "-did"
    if role == "consumer" and tunnel:
        host = "bpnl00000003azqp.tunnel.test"
    config = items[role, "controlplane"]["Config"]["Env"]
    did = next((v.split("=", 1)[1] for v in config if v.startswith("EDC_IAM_ISSUER_ID=")), "")
    require(re.fullmatch("did:web:" + re.escape(host) + ":[A-Z0-9]+", did), f"Unexpected local {role} DID")
    peer = "provider" if role == "consumer" else "consumer"
    wallet = items[peer, "identityhub"]["Id"]
    url = f"http://{host}/{did.split(':')[-1]}/did.json"
    for _ in range(30):
        try:
            doc = json.loads(docker("exec", wallet, "wget", "-qO-", "-T", "3", url, stderr=subprocess.DEVNULL))
            if doc.get("id") == did and doc.get("verificationMethod"):
                return
        except (subprocess.CalledProcessError, ValueError):
            pass
        time.sleep(2)
    raise RuntimeError(f"{peer} cannot retrieve the public {role} DID")


def verify(meta, settings):
    items = containers(meta["target"])
    validate_volumes(meta["target"], volumes(meta["target"], meta["tunnel"]), meta["id"])
    db = database(items, settings)
    db.verify(meta["baseline"])
    for role in ROLES:
        check_participant_did(items, role, meta["tunnel"])
        wallet = items[(role, "identityhub")]["Id"]
        did = json.loads(docker("exec", wallet, "wget", "-qO-", "-T", "8", f"http://issuer-did/{db.bpn}/did.json"))
        require(
            did["id"] == db.did
            and any(
                service.get("id") == db.did + "#credential-service"
                and service.get("serviceEndpoint") == db.issuance_url("v1beta")
                for service in did["service"]
            ),
            "Published issuer DID is stale",
        )
        for url in meta["baseline"][role]["wallet"]["urls"]:
            docker("exec", wallet, "wget", "-q", "-T", "8", "-O", "/dev/null", url)
        for service in (
            "identityhub",
            "controlplane",
            "dataplane",
            "participant-portal-backend",
            "federated-catalog",
        ):
            item = items.get((role, service))
            require(
                item and item["State"].get("Health", {}).get("Status") == "healthy",
                f"{role} {service} is not healthy",
            )
    print("Verified both public participant DIDs, the issuer and status lists.")


def save(state, meta, phase):
    meta["phase"] = phase
    temp = state / "migration.tmp"
    temp.write_text(json.dumps(meta, indent=2))
    temp.replace(state / "migration.json")


def rollback(state, meta):
    require(
        meta["phase"] in ("starting", "verified", "stopped"),
        "No new services started. The original volumes are still in place.",
    )
    validate_volumes(meta["source"], volumes(meta["source"], meta["tunnel"]))
    validate_volumes(meta["target"], volumes(meta["target"], meta["tunnel"]), meta["id"])
    sums = json.loads((state / "checksums.json").read_text())
    for name in volumes(meta["source"], meta["tunnel"]):
        require(checksum(state / (name + ".tar")) == sums[name + ".tar"], "Backup checksum mismatch")
    stop(containers(meta["target"]))
    save(state, meta, "stopped")
    print("Replacement stopped. Original projects and volumes remain in place.")
    print("EDC 0.13.0 stays offline. Recover only in isolation with the original release and source.env.")


def apply(state, meta, items, text, settings):
    source, target = meta["source"], meta["target"]
    target_file = state / "target.env"
    (state / "source.env").write_text(source_env(text, meta["tunnel"]))
    target_file.write_text(target_env(text, target, meta["tunnel"], state))
    save(state, meta, "building")
    print("Building the target images before stopping any service. Log:", state / "upgrade.log")
    with (state / "upgrade.log").open("w") as log:
        build_images(target, log)
        # Refuse to stop stale container IDs if a concurrent deployment changed the source.
        current = containers(source)
        require(
            {k: v["Id"] for k, v in current.items()} == {k: v["Id"] for k, v in items.items()},
            "The source project changed during the build",
        )
        check_plan(current, text, target, meta["tunnel"])
        save(state, meta, "backing-up")
        print(f"Stopping {source} and backing up its data to {state}")
        stop(current)
        backup(source, target, state, meta)
        save(state, meta, "copied")
        print("Migrating the private copy with no network access")
        with isolated_postgres(
            settings.get("POSTGRES_USER", "user"),
            settings["BPN_ISSUER"],
            target + "-local-infrastructure_postgres-data",
        ) as db:
            meta["baseline"] = db.check()
            db.prepare()
        urls = state / "status-lists"
        urls.write_text(
            "".join(f"{role} {url}\n" for role in ROLES for url in meta["baseline"][role]["wallet"]["urls"])
        )
        env = clean_env(target_file)
        save(state, meta, "starting")
        try:
            print("Starting the issuer and checking wallet access before starting participants")
            subprocess.run(
                [LOCAL / "scripts/up.sh", "--wallet-preflight", urls], env=env, stdout=log, stderr=log, check=True
            )
            if meta["tunnel"]:
                subprocess.run(
                    [
                        "bash",
                        "-ec",
                        """
                    LOCAL_DIR=$1
                    ENV_FILE=$TX_BOOTSTRAP_ENV_FILE
                    set -a
                    source "$ENV_FILE"
                    set +a
                    source "$LOCAL_DIR/scripts/compose-lib.sh"
                    compose consumer --profile tunnel up -d --no-deps --wait tailnet
                """,
                        "upgrade",
                        LOCAL,
                    ],
                    env=env,
                    stdout=log,
                    stderr=log,
                    check=True,
                )
            database(containers(target), settings).import_inventory()
            verify(meta, settings)
            save(state, meta, "verified")
        except (Exception, KeyboardInterrupt):
            print("Stopping the incomplete replacement. See", state / "upgrade.log", file=sys.stderr)
            stop(containers(target))
            save(state, meta, "stopped")
            raise
    print("Use this environment for the new stack. Do not rerun demo bootstrap.")
    print("export TX_BOOTSTRAP_ENV_FILE=" + shlex.quote(str(target_file)))


def main():
    parser = argparse.ArgumentParser(prog="./upgrade.sh", description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode, help_text in {
        "check": "inspect source containers, storage, issuer and wallet records",
        "dry-run": "rehearse archive and issuer SQL against temporary databases",
        "apply": "stop the source, make cold backups, upgrade copies and verify",
        "verify": "recheck the migrated inventory, history and credentials",
        "rollback": "stop the replacement and leave the original offline for isolated recovery",
    }.items():
        modes.add_argument("--" + mode, dest="mode", action="store_const", const=mode, help=help_text)
    parser.add_argument(
        "--env-file",
        type=Path,
        default=os.environ.get("TX_BOOTSTRAP_ENV_FILE", LOCAL / "local.env.example"),
        help="trusted source Compose local.env",
    )
    parser.add_argument("--state-dir", type=Path, help="private backup and state directory for this migration")
    args = parser.parse_args()
    os.umask(0o077)
    if args.mode in ("verify", "rollback") and args.env_file.name == "target.env":
        args.state_dir = args.state_dir or args.env_file.parent
        args.env_file = args.state_dir / "source.env"
    text = args.env_file.read_text()
    settings = environment(text)
    source = settings["COMPOSE_PROJECT_PREFIX"]
    target = source + "-v060"
    state = (args.state_dir or Path.home() / ".local/state/tx-bootstrap/v060" / source).resolve()
    print(f"Local migration {source} -> {target}")
    if args.mode in ("verify", "rollback"):
        meta = json.loads((state / "migration.json").read_text())
        require((source, target) == (meta["source"], meta["target"]), "Migration project mismatch")
        if args.mode == "rollback":
            rollback(state, meta)
        else:
            require(meta["phase"] == "verified", "No completed migration to verify")
            verify(meta, settings)
        return
    items = containers(source)
    db, tunnel, baseline = check_source(items, source, settings)
    check_plan(items, text, target, tunnel)
    if args.mode == "dry-run":
        rehearse(db)
    if args.mode == "apply":
        state.mkdir(mode=0o700, parents=True, exist_ok=False)
        meta = {
            "source": source,
            "target": target,
            "id": secrets.token_hex(16),
            "tunnel": tunnel,
            "baseline": baseline,
        }
        apply(state, meta, items, text, settings)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        # A subprocess command line may contain an ephemeral database password.
        print(f"Upgrade stopped: {Path(error.cmd[0]).name} exited with status {error.returncode}", file=sys.stderr)
        sys.exit(1)
    except (RuntimeError, ValueError, OSError, KeyError) as error:
        print("Upgrade stopped:", error, file=sys.stderr)
        sys.exit(1)
