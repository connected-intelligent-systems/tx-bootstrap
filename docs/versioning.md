# Versioning and releases

Source packages, Compose manifests and Helm charts share the version in
[`VERSION`](../VERSION). External components keep their upstream versions.

## Choose a build

Starting with 0.7.0, [build the application images](../deploy/README.md#build-application-images)
from the source revision matching your deployment. For a release, check out
the tag (for example `v0.7.0`) and use version `0.7.0` for the chart or
Compose package. For an unreleased commit, use the charts and manifests
under `deploy/` from the same checkout as the images.

The build script tags images with `VERSION`. Multiple builds of the same
version can produce different images as base images and system packages
change. Registry builds record the exact digests in the generated files.
Keep those files and the corresponding images for upgrades and rollbacks.
The local demos use the separate tag `local`.

Releases through 0.5.4 are [deprecated](security.md#connector-versions).
[Replace those deployments](security.md#replace-an-affected-deployment) using
empty storage. Existing 0.6.0 deployments can retain their storage for 0.7.0.

## Prepare a release

To prepare a patch after `0.7.0`, run these commands from the repository root.

```sh
npm run version:set -- 0.7.1
npm run version:check
```

Commit all files changed by `version:set` through a pull request. The command
synchronizes package metadata, lock files, charts, and image references.
Use patch versions for compatible fixes, minor versions for features, and
major versions for breaking changes. Before `1.0.0`, a minor release may carry
a documented breaking change.

After the version update is merged, tag the intended release commit using the
version recorded in that checkout.

```sh
git tag "v$(cat VERSION)"
git push origin "v$(cat VERSION)"
```

CI checks the version, builds the application images on the runner, scans
them and checks their notices. The [release workflow](../.github/workflows/release.yml)
publishes the four Compose manifests and two Helm charts to GHCR only
when a pushed `vX.Y.Z` tag matches `VERSION`. Use the full version without
the `v` prefix. Branch names, commit hashes, minor versions and `latest`
are no longer published as aliases.

Pull requests, pushes to `main` and manual runs of the deployment workflows
only validate builds and packages. Application images stay on the CI runner.

## Release notes

- [0.7.0](releases/0.7.0.md) — Build your own application images, updated license notices
- [0.6.0](releases/0.6.0.md) — Fresh installation required, connector security fix and updated services

### Deprecated releases

These notes preserve the change history. The deprecation also covers 0.1.x.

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
