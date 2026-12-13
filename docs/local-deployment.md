# Local Compose deployment

The demo runs an operator, a provider and a consumer on one machine.
They share a PostgreSQL server with separate databases and each has its
own Vault. For Rancher Desktop, see [Local Kubernetes](../deploy/local_k8s/README.md).

## Start and verify

If you ran an earlier version, [retire it first](#replace-an-older-installation).
Use a trusted machine with Docker, Compose v2 and internet access. Run from
the repository root.

```sh
deploy/local_compose/scripts/up.sh
deploy/local_compose/scripts/bootstrap.sh
deploy/local_compose/scripts/e2e.sh
```

- `up.sh` builds the images, starts the services and prints the local URLs.
- `bootstrap.sh` onboards the demo participants and creates a provider asset.
  Rerunning it replaces the demo onboarding records.
- `e2e.sh` changes the provider control plane's network address and checks
  discovery, negotiation, transfer, token refresh and rejection after expiry.

## Open the portals

| Service              | Default URL              | Authentication               |
| -------------------- | ------------------------ | ---------------------------- |
| Operator console     | <http://localhost:39080> | Network trust, loopback only |
| Provider portal      | <http://localhost:29283> | Basic Auth                   |
| Consumer portal      | <http://localhost:19283> | Basic Auth                   |
| Provider machine API | <http://localhost:29282> | Scoped bearer token          |
| Consumer machine API | <http://localhost:19282> | Scoped bearer token          |

Sign in to either portal with `admin` / `local-admin-password`. The demo
uses HTTP and shared credentials. Keep the ports bound to loopback.

For machine access, create a scoped token under **Settings → API clients**
in the portal. See [participant API access](participant.md#api-access).

## Configure the demo

The scripts use [local.env.example](../deploy/local_compose/local.env.example)
by default. To use a custom copy, export its absolute path for all commands.

```sh
export TX_BOOTSTRAP_ENV_FILE=/absolute/path/to/local.env
```

Keep files containing your own credentials outside version control. The
example selects in-repository Compose manifests and locally built application
images. If you previously used prebuilt images, restore the local image names
and Compose paths from the example before running `up.sh`.

`PROVIDER_DEMO_ASSET_URL` defaults to the bundled
`http://demo-data-api:8080/data` service. Set it to another reachable endpoint
to use your own demo data.

To change the portal login, generate a bcrypt entry at the password prompt.

```sh
htpasswd -nB admin
```

Update `PORTAL_BASIC_AUTH_USERS`, `PORTAL_ADMIN_USERNAME`, and
`PORTAL_ADMIN_PASSWORD` together in your environment file. Single-quote the
htpasswd value so its dollar signs remain literal.

## Replace an older installation

For a 0.6.0 to 0.7.0 update, keep your project name, configuration and volumes.
The replacement procedure below applies to releases through 0.5.4.

Both 0.6.0 and 0.7.0 use the project prefix `tx-bootstrap-v06` and shared network
`tx-bootstrap-v06-public`. The ports are unchanged. Keep old volumes
offline.

1. [Isolate affected connectors](security.md#replace-an-affected-deployment)
   and save logs. From the **old checkout** with its original environment
   and tunnel setting, run `deploy/local_compose/scripts/down.sh` without
   `--volumes` to free the ports.
2. [Back up the stopped volumes](#back-up-local-volumes), bind mounts,
   configuration and secrets. Verify a restore offline.
3. Start with a clean shell, the new checkout and its `local.env.example`.
   Follow [Start and verify](#start-and-verify). The demo creates sample
   data only. Re-enroll other participants separately.

If startup refuses an old volume, choose a fresh `COMPOSE_PROJECT_PREFIX`.
Use the same new network name for `TX_BOOTSTRAP_PUBLIC_NETWORK`,
`OPERATOR_EDGE_NETWORK` and `PARTICIPANT_PUBLIC_NETWORK`. Unset
`COMPOSE_PROJECT_NAME` and `TRACTUSX_EDC_TAG`.

### Back up local volumes

Use `docker volume ls` and `docker volume inspect` to confirm the exact
project and volume names. For each stopped volume, set `VOLUME` to its
name and `BACKUP_DIR` to an existing protected directory on encrypted
storage. This example writes a new archive and checks that it can be read.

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

Run `deploy/local_compose/scripts/down.sh` to stop the demo and retain its
data for the next `up.sh`. Keep the original environment file and tunnel
setting for both commands.

**Destructive reset.** This deletes the project's named volumes, including
databases and Vault keys. Check the project and backups first.

```sh
deploy/local_compose/scripts/down.sh --volumes
```

Set `REMOVE_NETWORK=1` only if no other projects need the shared network.
See [local tunnel mode](participant-tunnel.md#local-tunnel-mode) for a
consumer behind the operator tunnel.
