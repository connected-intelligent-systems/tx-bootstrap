# Versioning and releases

All repository-owned packages, container images, Compose artifacts, and Helm
charts share the semantic version in [`VERSION`](../VERSION). External
components keep their upstream versions.

## Choose a build

**All releases through 0.5.4 are deprecated and unsupported.** The default
connectors are affected by [CVE-2026-126086](https://www.eclipse.org/lists/tractusx-dev/msg00787.html).
0.6.0 starts a new support baseline and requires a
[fresh installation](security.md#replace-an-affected-deployment).
Historical tags remain available for traceability. The examples below show
the tag format.

| Build       | Version format           | Use                              |
| ----------- | ------------------------ | -------------------------------- |
| Release     | `0.6.0`                  | A published, fixed stack version |
| Development | `0.6.0-dev.sha.<commit>` | A specific build from `main`     |
| Local       | `local`                  | Images built from your checkout  |

Prefer an explicit release, development version, or digest for repeatable
deployments. Floating aliases such as `latest` can change.

## Prepare a release

From the repository root, set the next version and validate it. For example,
to prepare a patch after `0.6.0`:

```sh
npm run version:set -- 0.6.1
npm run version:check
```

Commit all files changed by `version:set` through a pull request. The command
synchronizes package metadata, lock files, charts, and image references.
Use patch versions for compatible fixes, minor versions for features, and
major versions for breaking changes. Before `1.0.0`, a minor release may carry
a documented breaking change.

After the version update is merged, tag the intended release commit using the
version recorded in that checkout:

```sh
git tag "v$(cat VERSION)"
git push origin "v$(cat VERSION)"
```

CI checks that the tag and metadata agree, publishes application images and
Compose artifacts, then publishes the matching Helm charts. Pushes to `main`
also publish immutable development builds. See the
[release workflow](../.github/workflows/release.yml) for the publication steps.

## Release notes

- [0.6.0](releases/0.6.0.md) — Fresh installation required, connector security fix and updated services

### Deprecated releases

The following versions and all earlier 0.1.x builds are affected. Keep them offline.

- [0.5.4](releases/0.5.4.md) — Quick catalog retries and a refresh button, onboarding a revoked BPN again
- [0.5.3](releases/0.5.3.md) — Compose gateways follow recreated services, local Kubernetes ingress address
- [0.5.2](releases/0.5.2.md) — Tunnel route refresh DNS, transfer retry after new agreements, local Vault 2.0.2
- [0.5.1](releases/0.5.1.md) — Participant DID self-resolution over HTTPS and stable Vault tokens
- [0.5.0](releases/0.5.0.md) — Tractus-X EDC 0.13.0, DSP 2025-1 and the portal's Access tab
- [0.4.1](releases/0.4.1.md) — Tunnel route polling and participant certificate fixes
- [0.4.0](releases/0.4.0.md) — Catalog and portal security fixes, verified tunnel routing
- [0.3.1](releases/0.3.1.md) — Operator deployment fixes and console API key prompt
- [0.3.0](releases/0.3.0.md) — Optional participant tunnels and documentation site
- [0.2.1](releases/0.2.1.md) — S3 secret references in the portal
- [0.2.0](releases/0.2.0.md) — S3 HTTP-pull and Compose network changes
