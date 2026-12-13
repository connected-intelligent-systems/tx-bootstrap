# tx-bootstrap

Build a Tractus-X-style dataspace with operator services, participant
connectors, and web portals. tx-bootstrap provides a complete local demo and
reusable deployment packages for development and research.

> You can keep existing 0.6.0 storage for [0.7.0](releases/0.7.0.md).
> [Releases through 0.5.4](security.md#connector-versions) require a fresh installation.

## Start here

The [Local Compose guide](local-deployment.md) starts an operator, a provider,
and a consumer, then verifies a data exchange. It is the quickest way to try
the project. Use [Local Kubernetes](../deploy/local_k8s/README.md) to run the
same roles on Rancher Desktop.

For other environments, [build your application images](../deploy/README.md#build-application-images)
from the same checkout as the deployment files. From 0.7.0 onward the
project publishes Compose manifests and Helm charts without runtime images.

## How it fits together

The **operator** manages participant invitations, credential issuance, and the
Business Partner DID Resolution Service (BDRS), which maps participant
identifiers to their DIDs. A DID is the public identity used by a connector.

Each **participant** runs its own identity wallet, Tractus-X EDC connector,
catalog, and portal. The portal handles onboarding and data exchange.
The local provider and consumer each keep their own identity, credentials
and data.

Local environments include PostgreSQL and Vault. Reusable Compose applications
and Helm charts connect to PostgreSQL and Vault supplied by your platform.

## Guides

| Goal                                         | Guide                                                   |
| -------------------------------------------- | ------------------------------------------------------- |
| Choose a deployment format                   | [Deployment options](../deploy/README.md)               |
| Replace an older installation                | [Security review](security.md)                          |
| Deploy to Kubernetes                         | [Helm charts](../deploy/helm/README.md)                 |
| Prepare databases                            | [PostgreSQL provisioning](../deploy/database/README.md) |
| Manage participants and invitations          | [Operator services](operator.md)                        |
| Onboard and use a connector                  | [Participant runtime](participant.md)                   |
| Connect a participant without public ingress | [Participant tunnel](participant-tunnel.md)             |
| Share objects from S3 storage                | [S3 HTTP-pull](s3-http-pull.md)                         |
| Build or change the project                  | [Development](development.md)                           |

See [Versioning and releases](versioning.md) for release notes and artifact
versions. Source code is available on
[GitHub](https://github.com/connected-intelligent-systems/tx-bootstrap) under
the [MIT License](../LICENSE) with [third-party notices](../THIRD_PARTY_NOTICES.md).
