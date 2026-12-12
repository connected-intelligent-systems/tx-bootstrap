# tx-bootstrap

Copyright (c) 2026 Deutsches Forschungszentrum für Künstliche Intelligenz (DFKI).

DFKI distributes its original work under the [MIT License](LICENSE).
Third-party components retain their own licenses. See the
[third-party notices](THIRD_PARTY_NOTICES.md) and [license texts](licenses/).

tx-bootstrap is an independent project. Eclipse Tractus-X is a trademark of
the Eclipse Foundation. The upstream projects and their contributors retain
their respective rights.

## Changes to Tractus-X EDC

The control plane uses the Tractus-X EDC 0.12.3 runtime. DFKI updates Alpine
packages and loads seven policy classes compiled from
[upstream commit 0cc3ef8](https://github.com/eclipse-tractusx/tractusx-edc/commit/0cc3ef8ad51ed0b5949a1f6f510450ce5d5240a4)
before the runtime JAR to enforce usage and provisioning deadlines.
The data planes update Alpine packages. The S3 variant adds a separate
tx-bootstrap extension. Both runtime JARs remain unchanged.

The Apache-2.0 policy classes carry the following copyright notices.

- Copyright (c) 2023 Bayerische Motoren Werke Aktiengesellschaft (BMW AG)
- Copyright (c) 2025 Fraunhofer-Gesellschaft zur Förderung der angewandten Forschung e.V.
- Copyright (c) 2025 Contributors to the Eclipse Foundation
- Copyright (c) 2026 Contributors to the Eclipse Foundation

DFKI adapted the Tractus-X EDC 0.12.3 control-plane OpenAPI description for
the participant gateway. The generated document selects operations, remaps
paths, changes authentication and responses, and adds catalog and proxy APIs.
The adapted description retains the upstream Apache-2.0 license.

## Earlier distributions

These credits and accompanying license texts also apply to the corresponding
components in tx-bootstrap 0.6.0. Keep them with copies of that release.
