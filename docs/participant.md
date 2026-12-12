# Participant runtime

Each participant runs an Identity Hub wallet, EDC control and data planes,
a federated catalog, and a portal for onboarding and data exchange.

## Deploy

Use [Local Compose](local-deployment.md) for a complete provider/consumer demo.
For your own deployment, provision PostgreSQL and an isolated Vault, then use
the [Compose application](../deploy/README.md) or
[participant Helm chart](../deploy/helm/participant/README.md).

The initialization job prepares the wallet and connector keys automatically.
The participant portal stores its onboarding state in PostgreSQL; database
migrations run before the portal starts.

## Connector security update

[CVE-2026-126086](https://github.com/advisories/GHSA-c428-7pwp-hf5x) can let a
participant pass credential checks without holding the required credentials.
The [Tractus-X maintainers](https://www.eclipse.org/lists/tractusx-dev/msg00787.html)
recommend [0.12.3](https://github.com/eclipse-tractusx/tractusx-edc/releases/tag/0.12.3).
They do not plan a fix for 0.13.0. The connector defaults in tx-bootstrap
through 0.5.4 are affected. Isolate affected participants from untrusted
peers until replaced. Review agreements and transfers accepted during the
exposure window before resuming data exchange.

### Existing databases

**Do not point 0.12.3 at a 0.13.0 connector database.** In an isolated
rehearsal the control plane reported healthy, then the catalog task failed
with `relation "edc_federated_catalog" does not exist`. The
[0.13.0 migrations](https://github.com/eclipse-tractusx/tractusx-edc/tree/0.13.0/edc-extensions/migrations/connector-migration/src/main/resources/migrations/connector)
drop that cache table and add columns for claims and data address aliases.
Check the connector database as its owner.

```sql
SELECT version, description, success FROM flyway_schema_history
ORDER BY installed_rank DESC LIMIT 5;
SELECT to_regclass('edc_federated_catalog');
```

The 0.12.3 connector migrations end at `1.6.2`. Version 0.13.0 adds `1.7.0`,
`1.8.0` and `1.9.0`. Do not delete migration history or reset persistent
volumes. The tx-bootstrap federated catalog has separate storage.

For the standard local 0.5.4 Compose stack, the
[upgrade tool](local-deployment.md#upgrade-from-054) preserves the old schema
on a private copy and imports the connector inventory into a clean schema.
The archived records remain separate from the active connector.

### Rehearse with a separate connector database

1. Pause exchanges and take a consistent backup of PostgreSQL, Vault and
   application state. Record the assets, policies, contract definitions and
   outstanding work for each participant. Restore the backup in isolation
   with no access to live peers or external callbacks.
2. Keep the restored wallets, portal databases and Vault mounts. Provision
   a new empty connector database per participant. Point **both** planes at
   the same new database using `PARTICIPANT_EDC_JDBC_URL` in source Compose.
   If a provisioner uses `PARTICIPANT_EDC_DB_NAME`, update that name too.
3. Start the matching components below. Check for successful migration to
   `1.6.2`, the presence of `edc_federated_catalog` and no catalog errors.
   Republish the reviewed policies, assets and contract definitions from
   their source. Compare their IDs and contents with the intended configuration.
4. Negotiate new agreements and transfers. Confirm that the application
   receives data using newly issued access tokens. Review unfinished orders
   before resuming them to avoid duplicate work.

This procedure keeps the old agreements, transfers and claims in the original
database for reconciliation. They will **not** appear in the new connector.
Archive the old database securely and keep it offline. If you need the
history in the active connector, plan a separate data conversion before
switching over.

### Deploy matching participant components

- Follow the [wallet and issuer upgrade steps](security.md#upgrade-an-existing-stack).
  An existing issuer can keep advertising the old credential request URL
  even after its image is updated.
- Replace the participant deployment artifact, control plane, data plane,
  portal and federated catalog together. Published Compose artifacts pin
  digests. Changing a tag in an old environment file can leave the old images
  in place. Check the rendered images and any Helm overrides.
- When testing an unreleased checkout, build the participant images locally.
  The published 0.5.4 artifacts predate this change.
- Source Compose requires `EDC_CONTROLPLANE_IMAGE` and `EDC_DATAPLANE_IMAGE`.
  Remove the obsolete `TRACTUSX_EDC_TAG`. Use the
  [tx-bootstrap control plane](../apps/edc-controlplane/README.md) built on
  0.12.3. It includes upstream usage deadline enforcement missing from stock
  0.12.3. The local scripts build it automatically. Helm uses
  `controlPlane.image` with the stack version.
- Use `tx-bootstrap-edc-dataplane-base` for standard transfers or
  `tx-bootstrap-edc-dataplane` for [S3 HTTP-pull](s3-http-pull.md).
  Both use the same 0.12.3 runtime. Rebuild any custom data planes.
  Helm uses `dataPlane.image` with the stack version.
- Custom control-plane settings use `TX_EDC_IAM_IATP_*` and
  `EDC_IAM_TRUSTED-ISSUER_*`. IdentityHub 0.5.0 uses plain participant
  BPNs in credential URLs. If multiple participants share a Docker network,
  use a unique wallet hostname per participant in both
  `TX_EDC_IAM_IATP_CREDENTIALSERVICE_URL` and `EDC_IAM_STS_OAUTH_TOKEN_URL`.
  The data plane uses the BPN as its participant ID.
- Keep the v3 discovery URL for participant API clients. The portal maps it
  to the connector's `/v4alpha/connectordiscovery/dspversionparams` endpoint.
  Keep the built-in catalog listener on port 8082 private.

If you override data plane health checks, keep the selector's availability
check. From the control plane network, a GET to
`http://dataplane:8083/api/dataplane/control/v1/dataflows/check` in Compose
should return HTTP 204. A data plane can answer the generic readiness check
but return 404 on this route, causing transfers to fail with
`No dataplane found`. Keep port 8083 private.

Verify discovery, negotiation, an HTTP-pull transfer, token refresh and denial
of an expired offer on the isolated stack before restoring traffic. Repeat
the transfer after restarting the connectors.

## Onboarding

1. Ask the operator to create an invitation and provide your assigned BPN.
2. Configure `PARTICIPANT_BPN` and `ONBOARDING_REGISTRATION_TOKEN` with those
   values. Keep the token secret.
3. Set your public hostname and the operator's endpoints, then start the stack.
4. Open the participant portal. It submits the DID and connector endpoints,
   waits for operator setup, and requests credentials from the local wallet.
5. Once onboarding is active, use the portal to manage assets, discover data,
   negotiate contracts, and transfer data.

Without an invitation, the portal shows a missing-invite status. An existing
invitation can also be attached through `/api/onboarding/attach`.

If the operator replaces your invitation token, attach the replacement even
when its case ID is unchanged. The portal validates and saves the new secret
without discarding its credential request history. Token recovery keeps the
previous token valid if the replacement email cannot be sent.

## Main configuration

| Setting                                            | Purpose                                               |
| -------------------------------------------------- | ----------------------------------------------------- |
| `PARTICIPANT_BPN`                                  | Assigned BPN                                          |
| `PARTICIPANT_CONTEXT_ID`                           | Stable, unique connector context ID                   |
| `PARTICIPANT_PUBLIC_HOST`, `PARTICIPANT_DID_HOST`  | Public connector and DID hostnames; usually identical |
| `BPN_ISSUER`, `ISSUER_DID_HOST`, `BDRS_SERVER_URL` | Operator identity and directory endpoint              |
| `ONBOARDING_DATASPACE_ADMIN_API_URL`               | Operator onboarding API URL, including `/api`         |
| `ONBOARDING_REGISTRATION_TOKEN`                    | Invitation supplied by the operator                   |
| `PARTICIPANT_PORTAL_AUTH_MODE`                     | `forwarded-header` for authenticated deployments      |

Use unique database names and credentials per participant. The
[database guide](../deploy/database/README.md) describes provisioning. The
[Compose manifest](../deploy/compose/participant.compose.yaml) is the full
reference for required database, Vault, image, and endpoint variables.

Public URLs default to HTTPS paths under `PARTICIPANT_PUBLIC_HOST`. If your
proxy uses different paths, override the `PUBLIC_*` settings, including
`PUBLIC_DATAPLANE_TOKEN_REFRESH_ENDPOINT`. Keep the trailing slash in
`PUBLIC_DATAPLANE_BASE_URL`.

## Public and private access

Expose only the connector's public routes through HTTPS:

| Route                                         | Purpose                       |
| --------------------------------------------- | ----------------------------- |
| `/{BPN}/did.json` and `/.well-known/did.json` | Participant identity          |
| `/api/v1/dsp/*`                               | Dataspace Protocol            |
| `/api/public/*`                               | Authorized data transfer      |
| `/api/credentials/*`                          | Credential service            |
| `/.well-known/api/*`                          | Version and service discovery |

Keep the portal, management and wallet administration APIs, Vault, and
PostgreSQL on private networks. For participants without public ingress, use
the optional [operator tunnel](participant-tunnel.md).

The portal requires a trusted authentication proxy when using
`forwarded-header`. Set `PARTICIPANT_PORTAL_AUTH_HEADER` to the identity header
that the proxy overwrites. The local demo supplies Basic Auth gateways.
Unauthenticated `none` mode grants administrator access and is suitable only
for isolated development.

## API access

Create scoped machine tokens under **Settings → API clients** in the portal.
Copy the token at creation or rotation; it is shown only once. Send it as:

```text
Authorization: Bearer txb_...
```

The participant-facing API provides:

| Path                            | Purpose                                                       |
| ------------------------------- | ------------------------------------------------------------- |
| `/api/management`               | Allowed EDC catalog, asset, contract, and transfer operations |
| `/api/federated-catalog/v1`     | Cached catalog search and read-only SPARQL                    |
| `/api/data/{transferProcessId}` | Access negotiated HTTP data with the `data:proxy` scope       |
| `/api/openapi.json`             | API contract, including each operation's required scope       |

The OpenAPI contract is available without a token on the machine gateway.
Other routes require the matching scope. Local machine API URLs are listed
in the [local guide](local-deployment.md#open-the-portals).

The data proxy handles transfer credentials and token refresh internally.
Additional paths, query parameters, methods, and bodies require the provider
asset to enable the corresponding HTTP proxy capabilities. Prefer this proxy
to retrieving the underlying endpoint and credentials directly.

Provider responses are untrusted content. The proxy replaces their browser
security headers with a sandbox policy, so a document opened in the browser
cannot run scripts. Loading a proxy response as a script, style sheet, worker,
or frame returns HTTP 403.

SPARQL queries are read-only and bounded: they need an outer `LIMIT`, are
stopped after the configured timeout, and cannot use `SERVICE` to query other
endpoints. Only one query runs at a time; a concurrent request receives HTTP 503.

## API descriptions for shared data

A provider can attach an OpenAPI 3.x JSON or YAML description to an asset.
After a consumer receives access, the portal offers an interactive view bound
to that transfer's data proxy. Transfer credentials stay in the participant
backend. Uploaded server URLs and external references are removed.

For S3-backed assets, see [S3 HTTP-pull](s3-http-pull.md). Application build and
test commands are in [Development](development.md).
