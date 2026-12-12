# Security review

## Connector versions

[CVE-2026-126086](https://github.com/advisories/GHSA-c428-7pwp-hf5x)
can let a participant pass credential checks without the required credentials.
All tx-bootstrap releases through 0.5.4 are deprecated.

| tx-bootstrap        | Default Tractus-X EDC control plane | Action              |
| ------------------- | ----------------------------------- | ------------------- |
| 0.1.0 through 0.4.1 | 0.12.1                              | Isolate and replace |
| 0.5.0 through 0.5.4 | 0.13.0                              | Isolate and replace |
| 0.6.0 and 0.6.1     | 0.12.3                              | Keep 0.6 storage    |

The [Tractus-X advisory](https://www.eclipse.org/lists/tractusx-dev/msg00787.html)
recommends [0.12.3](https://github.com/eclipse-tractusx/tractusx-edc/releases/tag/0.12.3).
Upstream has [no fix planned for 0.13.0](https://github.com/eclipse-tractusx/tractusx-edc/releases/tag/0.13.0).
If you override images, check the deployed versions and digests.

## Replace an affected deployment

**Releases through 0.5.4 require a fresh installation.** There is no supported
migration from those releases. Skip these steps for a 0.6.0 to 0.6.1 update.
Never point EDC 0.12.3 at a 0.13.0 connector database.

1. Isolate the old connectors and pause exchanges. Preserve logs, agreements
   and transfer records. Review past access decisions for unexpected activity.
2. Stop writes. Back up databases, Vault, configuration, keys, catalogs and
   tunnel state together. Encrypt the backups, protect recovery material
   separately and verify a restore offline.
3. Start with the 0.6.1 configuration, empty databases, new Vault mounts,
   credentials and persistent volumes. Keep old data offline. Follow the
   [Compose](local-deployment.md#replace-an-older-installation),
   [Rancher Desktop](../deploy/local_k8s/README.md#replace-an-older-installation)
   or [reusable deployment](../deploy/README.md) guide.
4. Coordinate endpoint and key changes with peers. Retire old tokens and
   credentials, re-enroll participants and tunnels, and verify fresh issuance.
5. Recreate assets and policies, negotiate new agreements and test a transfer.
   Check that access is denied after expiry before reopening the deployment.

## Protect existing wallet credentials

Keep the issuer's status lists reachable from every wallet, including during
restarts. Check that the URLs in issued credentials return HTTP 200 from each
wallet's network before restarting IdentityHub.

The [IdentityHub credential watchdog](https://github.com/eclipse-edc/IdentityHub/blob/v0.18.0/extensions/common/credential-watchdog/src/main/java/org/eclipse/edc/identityhub/common/credentialwatchdog/CredentialWatchdog.java)
can mark a credential `ERROR` after a failed status check. Later checks skip
that state. Restore issuer connectivity, verify revocation status and request
fresh credentials if appropriate. Never reset credential state in SQL or
disable revocation checks.

## Deployment boundaries

- **Local Compose** binds host ports to loopback by default. The operator
  console trusts its network. Participant portals use shared demo passwords.
- **Rancher Desktop** uses an API key for the console. Both participant
  portals grant administrator access without authentication. Keep the
  HTTP ingress isolated. Both local setups store Vault unseal material
  alongside the deployment.
- **Shared deployments** need HTTPS, authenticated administrative access,
  scoped machine tokens and separate Vault identities. A trusted proxy must
  overwrite client-supplied identity headers and prevent direct access to
  the backend. Keep PostgreSQL, Vault and management APIs private.

## Dependency findings

The 12 December 2026 review found High-severity package matches in upstream
IdentityHub, IssuerService, BDRS, NGINX, Headscale, Vault and PostgreSQL images.
Scan the exact image digests and architectures you deploy. The repository's
[application checks](../.github/workflows/quality.yml) and
[image checks](../.github/workflows/docker-images.yml) do not cover every
external service.

### PostgreSQL image

Local Compose runs `postgres:16.16-alpine` as its database. Both local
setups also use that image for provisioning jobs. CloudNativePG manages
the Kubernetes database server separately. Reusable deployments supply
their own database.

Trivy flagged [CVE-2025-68121](https://pkg.go.dev/vuln/GO-2026-4337) in
Go 1.24.6, used to build `gosu` 1.20. **The checked binaries are unaffected.**
`govulncheck` matched only the library version. Neither the Linux ARM64 nor
AMD64 binary contained any `crypto/tls` functions. This assessment applies
to image index `sha256:38fc304aa5b136f221507ef048367b45c83eb46f171b72bb944de128966a79d6`.
Recheck when the image changes.
