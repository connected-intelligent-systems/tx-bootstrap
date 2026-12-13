# Development

## Set up

Use Node.js 26, npm 12, Python 3.12, and uv. The complete verification command
also needs Docker Compose v2, jq and Helm 4.2.1, matching CI.

Run from the repository root:

```sh
nvm use
npm ci
uv sync --locked --project apps/federated-catalog
npm run verify
```

`npm run verify` builds and checks the applications, runs their tests,
checks shell syntax, validates Compose configuration and renders Helm charts.
Set `TXB_TEST_DATABASE_URL` to a disposable PostgreSQL database to include
the network enrollment integration tests. Without it, that suite is skipped.
[Documentation builds](documentation.md) and [live exchanges](local-deployment.md#start-and-verify)
run separately.

## License checks

All Dockerfiles use the repository root as the build context so they can
include the same license files. For example, run
`docker build -f apps/participant-init/Dockerfile -t participant-init:test .`
and `node scripts/check-licenses.mjs image participant-init participant-init:test`.

`npm run verify` checks the source notices and both built web bundles.
When updating a browser dependency, verify the license and any notice in
its npm archive. If a text is missing, record its upstream source, add the
text to [licenses/browser](../licenses/browser/) and update the exact
version in [the build plugin](../scripts/browser-licenses.ts). Check
[third-party notices](../THIRD_PARTY_NOTICES.md) when changing dependencies.

## Work on one application

Use npm workspaces to run an application's scripts. For example:

```sh
npm run build --workspace @tx-bootstrap/operator-console
npm run test --workspace @tx-bootstrap/operator-console
```

Use [the local stack](local-deployment.md) to check changes that depend on
PostgreSQL, Vault, or other dataspace services. Its startup script builds the
local application images from your checkout.

Application-specific notes:

- [Operator console](../apps/operator-console/README.md)
- [Federated catalog](../apps/federated-catalog/README.md)
- [EDC control-plane image](../apps/edc-controlplane/README.md)
- [Standard and S3 data-plane images](../apps/edc-dataplane/README.md)
- [Participant API generation](../apps/participant-portal/server/src/openapi/README.md)

## Repository layout

| Directory                                    | Contents                                                                         |
| -------------------------------------------- | -------------------------------------------------------------------------------- |
| `apps/`                                      | Operator console, onboarding API, participant portal, catalog, and helper images |
| `packages/`                                  | Shared domain code, migrations, and UI runtime support                           |
| `deploy/compose/`                            | Reusable Compose applications                                                    |
| `deploy/helm/`                               | Operator and participant Helm charts                                             |
| `deploy/database/`                           | Database provisioning scripts                                                    |
| `deploy/local_compose/`, `deploy/local_k8s/` | Local reference environments                                                     |
| `docs/`                                      | User guides and release notes                                                    |

Keep related documentation changes with the code. Before preparing a release,
follow [Versioning and releases](versioning.md).
