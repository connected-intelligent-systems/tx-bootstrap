# Security policy

tx-bootstrap is intended for development and research. The supported
release line starts at 0.6.0. Use the most recent patched release on that
line and review the [known limitations](docs/security.md) before deployment.

**All versions through 0.5.4 are deprecated and unsupported.** Their default
connectors are affected by [CVE-2026-126086](https://github.com/advisories/GHSA-c428-7pwp-hf5x).
The 0.1.x through 0.4.x releases use Tractus-X EDC 0.12.1 and the 0.5.x
releases use 0.13.0. Isolate affected installations, preserve records for
review and [deploy 0.6.0 with empty storage](docs/security.md#replace-an-affected-deployment).
There is no supported migration. Historical tags remain for audit purposes.

## Reporting vulnerabilities

Use GitHub’s private vulnerability reporting option in the repository’s
Security tab if available. Otherwise, contact a maintainer privately.
Include the affected release, deployment mode, impact and a minimal,
sanitized reproduction. Omit secrets, private keys and participant data.
