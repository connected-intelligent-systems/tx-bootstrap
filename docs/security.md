# Security review and upgrades

The release branch uses Tractus-X EDC 0.12.3 for
[CVE-2026-126086](https://github.com/advisories/GHSA-c428-7pwp-hf5x).
Deploying a new image alone can leave a connector with an incompatible
database or a wallet with an obsolete issuer URL. Review both before cutover.

## Upgrade an existing stack

The [local upgrade tool](local-deployment.md#upgrade-from-054) automates
the copy and migration for the standard local 0.5.4 Compose deployment.
The following procedure also covers externally managed deployments.

1. Isolate the deployment from live peers. Pause exchanges, onboarding
   and issuance. Back up PostgreSQL, Vault and application state together.
   Rehearse on restored copies. Local Vault moves from 2.0.2 to 2.2.2.
   Keep the pre-upgrade backup for rollback.
2. Follow the [connector migration procedure](participant.md#existing-databases)
   for each participant that ran EDC 0.13.0. Both planes need a compatible
   connector database. Keep the original databases offline for reconciliation.
3. Update the operator, participant portal, initialization job and deployment
   configuration together. Check environment files, chart overrides and pinned
   digests. The clients now use the `v1beta` participant APIs in IdentityHub
   and IssuerService 0.5.0. The BDRS default is 0.7.0.
4. Inspect the issuer DID document at its published address. Find the
   `IssuerService` entry ending in `#credential-service`. A new issuer
   advertises `/v1beta/participants/<context>`. Before taking the issuer
   offline, stop the participant IdentityHub services that depend on its
   status lists. If the issuer advertises `/v1alpha/participants/<context>`,
   stop IssuerService and run the
   [endpoint migration](../deploy/database/sql/upgrade-issuer-endpoint.sql)
   as the owner of the **IssuerService database**. Use the existing DID,
   context and exact issuance base URL without a trailing slash. Supply
   connection credentials through PostgreSQL's normal credential store.

```sh
psql -X -d "$ISSUER_SERVICE_DB_NAME" \
  -v issuer_did="$ISSUER_DID" \
  -v issuer_context="$ISSUER_CONTEXT" \
  -v issuance_url="$ISSUER_ISSUANCE_URL" \
  -f deploy/database/sql/upgrade-issuer-endpoint.sql
```

The script updates one matching service and preserves other entries and
keys. Expect `UPDATE 1` on the first run and `UPDATE 0` on a repeat.
If the old URL remains, check the inputs and any custom DID publisher
before continuing. Restart IssuerService and verify the published URL.

### Protect existing wallet credentials

Bring the issuer and its gateway up first. Check that the status list URLs
in the existing credentials resolve and return HTTP 200 from each wallet's
network before starting IdentityHub. Local Compose now connects each wallet
to the shared network at container creation. Keep the status lists available
throughout operation, including during maintenance.

[Tractus-X IdentityHub 0.5.0](https://github.com/eclipse-tractusx/tractusx-identityhub/releases/tag/v0.5.0)
uses a [credential watchdog](https://github.com/eclipse-edc/IdentityHub/blob/v0.18.0/extensions/common/credential-watchdog/src/main/java/org/eclipse/edc/identityhub/common/credentialwatchdog/CredentialWatchdog.java)
that can mark credentials `ERROR` when a status check fails. Subsequent
checks skip that state. If this happens, pause exchanges, restore access
to the issuer and check the issuer's revocation records. Request fresh
credentials through authorized onboarding when appropriate. Never reset
the status in SQL or disable revocation checks.

For a read-only check, run this query in each participant's **wallet database**
before the upgrade and again after the first status check. In these versions,
`500` means `ISSUED` and `-100` means `ERROR`. The query omits credential
contents.

```sql
SELECT id, vc_state FROM credential_resource ORDER BY id;
```

### Verify the upgrade

1. Run initialization again. Existing local Vault application tokens inherit
   the narrower policy after Vault initialization runs. Verify the DID keys
   and compare credential IDs and wallet states with the backup before
   testing fresh issuance. Check each credential's issuer, subject and
   validity. A completed request can coexist with an invalid credential.
   Investigate any wallet error before resuming exchanges.
2. Confirm discovery, negotiation, an actual data read and rejection after
   expiry. Test both a fresh participant and a returning participant. The
   [local demo](local-deployment.md) recreates onboarding records, so use its
   bootstrap script only with disposable data.

## Dependency review on 12 December 2026

Trivy 0.77.0 scanned the npm and Python lockfiles including development
dependencies, eight local Linux ARM64 builds and selected upstream Linux
AMD64 images. The vulnerability database was updated at 13:08 UTC and the
Java database at 01:00 UTC. Counts are package findings. An advisory can
appear more than once. A listed fix can require an upstream image rebuild.

| Target                                                                                       | High | Critical | With a listed fix |
| -------------------------------------------------------------------------------------------- | ---: | -------: | ----------------: |
| npm and Python lockfiles                                                                     |    0 |        0 |                 0 |
| Operator apps, participant portal and initialization, EDC control plane and both data planes |    0 |        0 |                 0 |
| Federated catalog, Alpine 3.25 on ARM64 and AMD64                                            |    0 |        0 |                 0 |
| IdentityHub 0.5.0                                                                            |   24 |        0 |                24 |
| IssuerService 0.5.0                                                                          |   24 |        0 |                24 |
| BDRS 0.7.0                                                                                   |    9 |        0 |                 9 |
| NGINX unprivileged 1.30.9 Alpine 3.24                                                        |    3 |        0 |                 3 |
| Tailscale 1.106.5 and Traefik 3.7.22                                                         |    0 |        0 |                 0 |
| Local Headscale 0.29.8, per standard or debug image                                          |    7 |        0 |                 6 |
| Local Vault 2.2.2                                                                            |    8 |        0 |                 7 |
| Local PostgreSQL 16.16                                                                       |  102 |        2 |                38 |
| PostgreSQL 16.16 Alpine provisioner                                                          |   25 |        1 |                26 |

The previous Debian catalog image had 47 High package findings across
11 CVEs. The Python 3.12 Alpine image brings newer SQLite, ncurses and
util-linux packages. Only the build stage needs pip. Trivy found no High
or Critical issues on either architecture with the same database and
no exclusions. [Advisory coverage varies by distribution](https://trivy.dev/docs/latest/guide/scanner/vulnerability/).
All 36 catalog tests passed on ARM64 and in an x86-64 Linux VM with the
SPARQL sandbox required. The ARM64 runtime also read an existing catalog
snapshot written by the previous image.

The npm baseline had 42 High and one Critical finding. The quality workflow
now checks lockfiles including the dependencies bundled into the browser.
The [NGINX advisories](https://nginx.org/en/security_advisories.html) list
the gateway fixes in 1.30.9.

The PostgreSQL images include a Critical Go standard library finding in
`gosu` (CVE-2025-68121). The Debian image also includes a Critical
`libxml2` finding (CVE-2026-6653). These are component matches. Runtime
reachability remains unverified. Review the actual database, provisioner,
Vault and gateway images used in each environment. Rescan release digests
for every target architecture before rollout and track outstanding findings.

## What the rehearsals covered

### Local upgrade from 0.5.4

The [local upgrade tool](local-deployment.md#upgrade-from-054) was tested
with a disposable 0.5.4 operator, provider and consumer running EDC 0.13.0.
The emulated 0.5.4 catalog failed a SPARQL query on the ARM64 host, so the
rehearsal used a native build from the same tag. The old deployment completed
an exchange before the upgrade.

The direct migration copied nine volumes. The new connectors initialized
their own Flyway history through `1.6.2`. All seven inventory rows and six
issued credentials matched the source. Four agreement records and three
transfer records remained in the archived schemas. Both application roles
were denied access to those schemas. New agreements had distinct IDs.
The migrated deployment completed a transfer, token refresh and rejection
after expiry without another bootstrap. Rollback stopped the replacement
and preserved the original volumes.

The tunnel migration backed up fourteen volumes and restored the existing
Headscale and participant node identities. Both peers retrieved each
other's DID documents. The transfer, token refresh and expiry checks passed
without another enrollment. The inventory, archived history and six wallet
credentials still matched the source after the exchange.

### Wallet and application upgrades

A separate Compose rehearsal started with EDC 0.12.3, IdentityHub and
IssuerService 0.4.1, BDRS 0.6.0 and Vault 2.0.2. It kept the databases
and Vault volumes across the service upgrade.

- A transfer succeeded with existing credentials. Re-onboarding exposed a
  stale issuer endpoint and an old request ID. The endpoint migration
  updated one record on the first run and zero on the second. New onboarding
  cases now use the case ID for credential requests so the wallet can
  distinguish them from previous requests for the same participant.
- We compared two copies of the same provider wallet. With the previous
  network configuration, the watchdog logged
  `UnknownHostException: issuer-did` and marked all three credentials
  `ERROR`. They stayed in that state after connectivity returned. The
  second copy had network access at startup, fetched the status list and
  kept all three credentials `ISSUED`. The original incident lacked logs
  to confirm the same cause.
- We then upgraded both original wallets without reissuing credentials.
  All six remained `ISSUED`, with unchanged IDs and signed contents after
  the exchange. The local end-to-end test checks issuer access from a new
  container for each wallet, before any manual network connections.
- Both the upgraded and fresh stacks completed discovery, negotiation,
  transfer, token refresh and rejection after expiry. Tests also checked
  scoped reads, denied writes, client rotation and revocation, and denied
  Vault policy and token administration. The direct exchange passed again
  after restarting all three local Vault services and checking automatic
  unseal.
- The direct provider and tunnelled consumer completed enrollment,
  discovery, transfer, token refresh and expiry checks on a separate local
  stack. Recreating each wallet independently of `up.sh` preserved all
  six credentials. Both new containers fetched their status lists. The
  standalone tunnel test checked participant TLS, throttling and route
  withdrawal with a local certificate authority.
- Both Helm charts passed the configuration checks and were packaged
  locally. The review did not include a live Kubernetes rollout.

## Deployment boundaries

- Keep the local demo on a trusted machine. The console trusts its network
  by default, demo passwords are shared, and local Vault stores bootstrap
  material for automatic unseal. Each role's applications share access to
  its own KV mount. Protect the Docker networks and volumes accordingly.
- For a shared deployment, use authenticated operator access, scoped API
  clients and separate Vault identities. A trusted proxy must discard
  client-supplied identity headers and set its own. Block direct access to
  the backing services. Restrict Vault, PostgreSQL, issuer administration
  and connector management endpoints to their intended clients.
- Verify public ingress, TLS, network policies, secrets and backup recovery
  in the target environment. Local Compose tests and rendered Helm charts
  cannot establish those properties for a deployed cluster.
