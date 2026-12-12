# Security policy

tx-bootstrap is intended for development and research. Releases through
0.5.4 are unsupported because their default connectors are affected by
[CVE-2026-126086](https://github.com/advisories/GHSA-c428-7pwp-hf5x).
[Isolate affected deployments and install 0.6.0 with empty storage](docs/security.md#replace-an-affected-deployment).

## Reporting vulnerabilities

Use private vulnerability reporting in the repository's **Security** tab
if available. Otherwise, contact a maintainer privately. Include the
release, deployment mode, impact and a minimal reproduction. Omit
credentials, private keys and participant data.
