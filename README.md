# tx-bootstrap

Run a Tractus-X-style dataspace for development and research. The local
demo includes an operator, a provider and a consumer. The reusable Compose
applications and Helm charts use your own PostgreSQL and Vault services.

> **Upgrading from 0.6.0?** Keep your existing storage for [0.7.0](docs/releases/0.7.0.md).
> Releases through 0.5.4 require a fresh installation because of
> [CVE-2026-126086](https://github.com/advisories/GHSA-c428-7pwp-hf5x).
> [Back up and retire an older installation](docs/security.md#replace-an-affected-deployment).

## Quick start

On a trusted machine with Docker and Compose v2, run from the repository root.

```sh
deploy/local_compose/scripts/up.sh
deploy/local_compose/scripts/bootstrap.sh
deploy/local_compose/scripts/e2e.sh
```

The startup script builds the application images and prints the local URLs.
The provider and consumer portals use `admin` / `local-admin-password` for this
local demo only.

Run `deploy/local_compose/scripts/down.sh` to stop the demo and keep its data.

See the [Local Compose guide](docs/local-deployment.md) for configuration,
service URLs, and resetting the demo.

## Deploy on your own infrastructure

Starting with 0.7.0, build the application images from the matching source
checkout. The [local Kubernetes demo](deploy/local_k8s/README.md) also builds
its own images automatically. For other installations, run one of these commands.

```sh
# Load images into Docker on this host
./build-images.sh

# Or build and push to your registry for a Kubernetes cluster
./build-images.sh --registry registry.example.org/myteam
```

Use the generated [Compose environment file](deploy/README.md#build-application-images)
or [Helm values](deploy/helm/README.md#build-the-images). The project publishes
deployment manifests and charts. It no longer publishes application images.

## Documentation

The [documentation site](https://connected-intelligent-systems.github.io/tx-bootstrap/)
tracks `main`. The guides below match this checkout.

- [Security review](docs/security.md) and [reporting vulnerabilities](SECURITY.md)
- [Local Compose](docs/local-deployment.md) and [Local Kubernetes](deploy/local_k8s/README.md)
- [Deployment options](deploy/README.md) and [Helm charts](deploy/helm/README.md)
- [Operator services](docs/operator.md) and [Participant runtime](docs/participant.md)
- [Participant tunnel](docs/participant-tunnel.md)
- [S3 HTTP-pull](docs/s3-http-pull.md)
- [Development](docs/development.md), [releases](docs/versioning.md), and [editing the docs](docs/documentation.md)

## License

Copyright (c) 2026 Deutsches Forschungszentrum für Künstliche Intelligenz
(DFKI). The [MIT License](LICENSE) covers original tx-bootstrap work.
See [NOTICE](NOTICE.md) and [third-party notices](THIRD_PARTY_NOTICES.md)
for upstream material and the supplemental credits for 0.6.0.
