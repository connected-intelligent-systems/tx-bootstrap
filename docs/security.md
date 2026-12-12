# Security review

**All tx-bootstrap releases before 0.6.0 are deprecated.** Their default
connectors can accept a participant without the required credentials.
See [CVE-2026-126086](https://github.com/advisories/GHSA-c428-7pwp-hf5x)
and the [Tractus-X advisory](https://www.eclipse.org/lists/tractusx-dev/msg00787.html).

| tx-bootstrap        | Default Tractus-X EDC                                                          | Action                     |
| ------------------- | ------------------------------------------------------------------------------ | -------------------------- |
| 0.1.0 through 0.4.1 | 0.12.1                                                                         | Isolate and replace        |
| 0.5.0 through 0.5.4 | 0.13.0                                                                         | Isolate and replace        |
| 0.6.0               | [0.12.3](https://github.com/eclipse-tractusx/tractusx-edc/releases/tag/0.12.3) | Install with empty storage |

The table describes tagged defaults. Check actual image digests on custom
deployments. The [0.13.0 release](https://github.com/eclipse-tractusx/tractusx-edc/releases/tag/0.13.0)
has no planned fix. Updating an image cannot undo past exchanges.

## Replace an affected deployment

1. Restrict connectivity to affected connectors. Pause onboarding and
   exchanges. Preserve audit logs, agreements and transfer records. Review
   past access decisions and investigate any unexpected transfers.
2. Quiesce writes and take a consistent offline backup of all databases,
   Vault data, keys, configuration, secrets, catalogs and tunnel state.
   Protect recovery material separately. Verify restoration in isolation.
   Retain these records according to your data retention obligations.
3. Deploy matching 0.6.0 components from clean configuration and empty
   storage. Use new databases, Vault mounts and identities, secrets, and
   persistent volumes. Never attach a 0.13.0 connector database to 0.12.3.
   There is no supported in-place upgrade or import of historical state.
   See [local Compose](local-deployment.md#replace-an-older-installation),
   [local Kubernetes](../deploy/local_k8s/README.md) or
   [reusable deployments](../deploy/README.md).
4. Initialize the issuer and confirm the published `IssuerService` endpoint
   ends in `/v1beta/participants/<context>`. Coordinate key and endpoint
   changes with peers, retire obsolete credentials and tokens, re-enroll
   participants and tunnels, and verify newly issued credentials.
5. Recreate assets, policies and contracts from reviewed definitions. Test
   discovery, negotiation, an actual data read and rejection after expiry
   before restoring access. Keep the old stack offline.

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
after the first status check. In IdentityHub 0.5.0, `500` means `ISSUED` and
`-100` means `ERROR`. The query omits credential contents.

```sql
SELECT id, vc_state FROM credential_resource ORDER BY id;
```

A completed onboarding request can coexist with an invalid credential.
Verify issuer, subject, validity and revocation status before use.

## Dependency review on 12 December 2026

Trivy 0.77.0 scanned the npm and Python lockfiles including development
dependencies, eight local Linux ARM64 builds and selected upstream Linux
AMD64 images. The vulnerability database was updated at 19:19 UTC and the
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
| Local PostgreSQL and provisioner, 16.16 Alpine                                               |   25 |        1 |                26 |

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

The local PostgreSQL image and provisioner include a Critical Go standard
library finding in `gosu` (CVE-2025-68121). Using Alpine for the fresh
database also removes the Debian image's `libxml2` finding (CVE-2026-6653).
Package matches alone do not establish runtime reachability. Review the
actual database, provisioner, Vault and gateway images used in each
environment. Rescan release digests for every target architecture before
rollout and track outstanding findings.

## Verification scope

- The local Compose tests cover direct and tunnelled exchange, discovery,
  negotiation, transfer, token refresh and rejection after expiry. They
  also cover scoped reads, denied writes, client rotation and revocation,
  and denial of Vault policy and token administration.
- The wallet regression test checks issuer access from each new wallet's
  network before manual network connections. In an isolated restart test,
  both wallets kept their six credentials after recreation. The standalone
  tunnel test checked TLS, throttling and route withdrawal with a local CA.
- On Rancher Desktop, both charts passed lint and the operator, provider
  and consumer passed 14 smoke checks covering health, DID documents,
  participant APIs, catalogs and cross-participant connectivity. The test
  used isolated namespaces, new PostgreSQL and Vault storage, the existing
  CloudNativePG operator and restricted ingress. Data transfer and expiry
  were tested on Compose only.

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
