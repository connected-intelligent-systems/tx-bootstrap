# Local Compose deployment

Run one operator, one provider, and one consumer on your machine. The demo
includes PostgreSQL, a separate Vault for each role, and authenticated
participant portals. For Rancher Desktop, see
[Local Kubernetes](../deploy/local_k8s/README.md).

## Start and verify

For an existing local 0.5.4 deployment, use the [upgrade procedure](#upgrade-from-054)
before running any startup or bootstrap scripts. Other deployments need the
[upgrade checks](security.md#upgrade-an-existing-stack).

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

## Upgrade from 0.5.4

The repository root contains an upgrade tool for the standard local Compose
deployment with PostgreSQL 16, one operator and two onboarded participants.
It detects whether the consumer uses the local tunnel and preserves its
enrollment. The tool expects the standard database names, loopback bindings
and local issuer, with all wallet credentials in the `ISSUED` state.
Use Docker Compose v2, Bash and Python 3.9 or later. Run it from the new
checkout with the original projects still present and PostgreSQL running.
Keep a copy of the old checkout and its **trusted** environment file. If you
customized the source environment, point the commands at that file.

```sh
export TX_BOOTSTRAP_ENV_FILE=/absolute/path/to/previous/local.env
./upgrade.sh --check
./upgrade.sh --dry-run
```

With the standard settings you can omit the export. The checks inspect the
Compose projects, volumes, database versions, inventory, existing wallet
credentials and issuer URL. The dry run tests the database archival and
issuer SQL in a temporary PostgreSQL instance disconnected from the network.
It leaves the original services running and does not start the new connector.

Isolate the old deployment from untrusted peers. Pause exchanges, onboarding
and issuance, review pending work and confirm that the assets, policies and
business partner groups should still be published. Plan space for a cold
backup and a second set of data volumes. Then run the migration.

```sh
./upgrade.sh --apply
./upgrade.sh --verify
```

The tool builds the new images, stops the old projects, archives the data
volumes and checks their SHA-256 digests. It restores the archives under
a separate project prefix ending in `-v060`. Only the copies are upgraded.
It migrates the issuer endpoint and checks status-list access before
starting the wallets. EDC initializes its own 0.12.3 schema. The tool copies
assets, policies, contract definitions and business partner groups into it.
It checks the migrated inventory, historical records, credential fingerprints,
published issuer endpoint and service health. Use `--verify` again before
changing the migrated data.

**Existing agreements and transfers stay archived.** The connector cannot
use old agreements, resume old transfers or read the old claims. Review
outstanding work and negotiate new agreements. A database administrator can
inspect the `txb_054` schema in each copied connector database for reconciliation.
The [connector migration notes](participant.md#existing-databases) explain
why the old schema cannot serve the new connector.

After success, use the `export TX_BOOTSTRAP_ENV_FILE=...` command printed by
the tool for subsequent local scripts and new shells. Keep using that
`target.env` file. **Do not rerun `bootstrap.sh`** on migrated data. It
recreates demo onboarding records. Test a new exchange before admitting
live peers. The demo `e2e.sh` creates agreements, transfers and API clients,
so run it only against disposable demo data.

### Backups and rollback

By default, the tool creates a private directory at
`~/.local/state/tx-bootstrap/v060/<source-prefix>/`. To choose another
location, pass the same `--state-dir /absolute/new/directory` to the migration
commands. The directory must be new for `--apply`. Keep it outside the
repository on protected storage. It includes **unencrypted Vault data,
unseal material, database backups and environment files**. Protect and
retain it together with the original volumes and release.

If cutover fails, inspect `upgrade.log` and `migration.json` in that directory.
The tool stops an incomplete replacement if startup or verification fails.
For rollback after startup, run the following command using the same state
directory.

```sh
./upgrade.sh --rollback
```

Rollback checks the backups and stops the replacement. It preserves both
sets of volumes. The original projects remain offline because EDC 0.13.0
is vulnerable. For isolated recovery, use the original checkout and
`source.env` with the original volumes. Reconcile any changes made after
cutover separately. Do not use `down.sh -v` as a rollback command.

For externally managed databases, custom participants or Kubernetes, use
the [deployment-specific migration procedure](security.md#upgrade-an-existing-stack).

## Stop or reset

Stop the stack and keep its PostgreSQL and Vault data:

```sh
deploy/local_compose/scripts/down.sh
```

A later `up.sh` reuses the stored data. For an issuer upgrade, stop both
participant wallets before interrupting the issuer's status lists. See
[protect existing wallet credentials](security.md#protect-existing-wallet-credentials).
Local Vault unsealing is automated for this demo. Reusable deployments must
manage Vault themselves.

To delete the local demo data as well:

```sh
deploy/local_compose/scripts/down.sh --volumes
```

This removes the stack's current PostgreSQL and Vault volumes. Add
`REMOVE_NETWORK=1` to remove the shared Docker network too.

If upgrading from the older layout with a PostgreSQL container per role,
reset the demo before starting the shared-database layout. Old database
volumes cannot be merged automatically. Reset Vault together with PostgreSQL
to avoid keeping keys for deleted wallet contexts; unused legacy volumes may
still need separate removal.

## Deployment model

The roles share one PostgreSQL server but use separate databases, credentials,
and Vaults. Docker networks separate backend traffic from public protocol
endpoints. The local public network simulates connectivity between the three
organizations.

For deployments beyond this demo, use the [deployment guide](../deploy/README.md).
Optional [local tunnel mode](participant-tunnel.md#local-tunnel-mode) exercises
a consumer that receives public traffic through the operator's tunnel.
