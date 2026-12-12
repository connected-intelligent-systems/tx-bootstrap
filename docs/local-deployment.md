# Local Compose deployment

Run one operator, one provider, and one consumer on your machine. The demo
includes PostgreSQL, a separate Vault for each role, and authenticated
participant portals. For Rancher Desktop, see
[Local Kubernetes](../deploy/local_k8s/README.md).

## Start and verify

**0.6.0 requires empty storage on first install.** All earlier versions
are deprecated. If you have an older stack, [retire it first](#replace-an-older-installation).

You need Docker with Compose v2 and internet access for image builds and
bootstrap tools. Run from the repository root:

```sh
deploy/local_compose/scripts/up.sh
deploy/local_compose/scripts/bootstrap.sh
deploy/local_compose/scripts/e2e.sh
```

- `up.sh` builds the local images and starts the infrastructure and applications.
- `bootstrap.sh` creates the demo participants, prepares a provider asset, and
  completes onboarding. Rerunning it recreates the demo onboarding records.
- `e2e.sh` checks authentication, catalog access, contract negotiation, and a
  data transfer.

The first build can take a while. Wait for the application services to become
healthy before bootstrapping. The startup script prints the service URLs.

## Open the portals

| Service              | Default URL              | Authentication        |
| -------------------- | ------------------------ | --------------------- |
| Operator console     | <http://localhost:39080> | Local loopback access |
| Provider portal      | <http://localhost:29283> | Basic Auth            |
| Consumer portal      | <http://localhost:19283> | Basic Auth            |
| Provider machine API | <http://localhost:29282> | Scoped bearer token   |
| Consumer machine API | <http://localhost:19282> | Scoped bearer token   |

The local portal login is `admin` / `local-admin-password`. These credentials
and the HTTP-only setup are for local development. Use HTTPS and an
authentication proxy for externally reachable deployments.

Create machine-client tokens under **Settings → API clients** in a participant
portal. The machine gateways serve `/api/management`, `/api/federated-catalog`,
and `/api/data/`; `/api/openapi.json` describes the available operations.
See [Participant API access](participant.md#api-access).

## Configure the demo

The scripts use [local.env.example](../deploy/local_compose/local.env.example)
by default. To use a custom copy, export its absolute path before running any
of the lifecycle commands:

```sh
export TX_BOOTSTRAP_ENV_FILE=/absolute/path/to/local.env
```

Keep files containing your own credentials outside version control. The
example selects in-repository Compose manifests and locally built application
images. Change its image references to test published builds.

`PROVIDER_DEMO_ASSET_URL` defaults to the bundled
`http://demo-data-api:8080/data` service. Set it to another reachable endpoint
to use your own demo data.

To change the portal login, generate a bcrypt entry:

```sh
htpasswd -nbB admin 'new-password'
```

Update `PORTAL_BASIC_AUTH_USERS`, `PORTAL_ADMIN_USERNAME`, and
`PORTAL_ADMIN_PASSWORD` together in your environment file. Single-quote the
htpasswd value so its dollar signs remain literal.

## Replace an older installation

All releases through 0.5.4 are affected by the
[connector security issue](security.md). There is no in-place upgrade.
The default 0.6 project prefix is `tx-bootstrap-v06` and the network is
`tx-bootstrap-v06-public`. The published ports are unchanged.

1. Isolate the old stack and preserve logs and transfer records. From the
   **old checkout**, with its original environment file, project prefix and
   tunnel setting, run `deploy/local_compose/scripts/down.sh`. This frees
   the ports and retains named volumes.
2. Back up the stopped volumes, the environment file, bind-mounted data and
   secrets. Include PostgreSQL, all Vault data and recovery material, catalogs
   and any tunnel state. Use encrypted storage and verify a restore offline.
   Keep the backup for review. Do not mount it into 0.6.0.
3. Use a fresh checkout and shell. Start with the new `local.env.example`
   and fresh credentials. Remove old image overrides, `COMPOSE_PROJECT_NAME`, `TRACTUSX_EDC_TAG`
   and any previous `TX_BOOTSTRAP_ENV_FILE` or `TX_BOOTSTRAP_LOCAL_DIR`.
   Use the new defaults or choose a unique project prefix and matching
   public network names. Run [Start and verify](#start-and-verify).
4. Re-enroll participants and recreate any assets, policies and agreements
   you need. The demo bootstrap creates sample data only. Old volumes can
   remain offline until you decide to dispose of them.

### Back up local volumes

Use `docker volume ls` and `docker volume inspect` to confirm the exact
project and volume names. For each stopped volume, set `VOLUME` to its
name and `BACKUP_DIR` to an existing protected directory on encrypted
storage. This example writes a new archive and lists it for verification.

```sh
(
  set -euC
  umask 077
  docker volume inspect "${VOLUME:?}" >/dev/null
  archive="${BACKUP_DIR:?}/$VOLUME.tar"
  docker run --rm --network none \
    --mount "type=volume,source=$VOLUME,target=/source,readonly" \
    alpine:3.24 tar -C /source -cf - . > "$archive"
  tar -tf "$archive" >/dev/null
)
```

## Stop or reset

Within 0.6, `deploy/local_compose/scripts/down.sh` keeps data for the
next `up.sh`. Keep issuer status lists available while wallets are running.
See [wallet checks](security.md#protect-existing-wallet-credentials).

**Destructive reset.** Only after verifying your backups, run the following
from the checkout and environment belonging to the installation you want
to discard. It deletes the project's named volumes, including databases
and Vault keys. Use the original tunnel setting to include tunnel volumes.
Set `REMOVE_NETWORK=1` only if no other projects depend on that network.

```sh
deploy/local_compose/scripts/down.sh --volumes
```

## Deployment model

The roles share one PostgreSQL server but use separate databases, credentials,
and Vaults. Docker networks separate backend traffic from public protocol
endpoints. The local public network simulates connectivity between the three
organizations.

For deployments beyond this demo, use the [deployment guide](../deploy/README.md).
Optional [local tunnel mode](participant-tunnel.md#local-tunnel-mode) exercises
a consumer that receives public traffic through the operator's tunnel.
