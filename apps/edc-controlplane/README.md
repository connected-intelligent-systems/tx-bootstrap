# Participant control plane

The [Dockerfile](Dockerfile) pins the official Tractus-X EDC
[0.12.3 image](https://github.com/eclipse-tractusx/tractusx-edc/releases/tag/0.12.3)
with the credential verification fix for CVE-2026-126086. The stock
[date](https://github.com/eclipse-tractusx/tractusx-edc/blob/0.12.3/edc-extensions/cx-policy/src/main/java/org/eclipse/tractusx/edc/policy/cx/datausage/DataUsageEndDateConstraintFunction.java)
and [duration](https://github.com/eclipse-tractusx/tractusx-edc/blob/0.12.3/edc-extensions/cx-policy/src/main/java/org/eclipse/tractusx/edc/policy/cx/datausage/DataUsageEndDurationDaysConstraintFunction.java)
functions accept usage periods without enforcing them.

The build compiles only the seven policy classes changed by
[upstream PR 2668](https://github.com/eclipse-tractusx/tractusx-edc/pull/2668)
against the official JAR. Both use Eclipse EDC 0.15.1. The classes precede the
JAR on the classpath to enforce usage and provisioning deadlines at transfer
start and in the policy monitor. The runtime JAR and credential verification
code stay unchanged.

Build from the repository root with
`docker build -t tx-bootstrap-edc-controlplane:local -f apps/edc-controlplane/Dockerfile .`.
The local Compose and Kubernetes scripts already build this image.
Use `EDC_CONTROLPLANE_IMAGE` in source Compose deployments.

When updating the base, check whether the upstream release already enforces
deadlines. Remove the backport once the stock connector passes the
[end-to-end test](../../deploy/local_compose/scripts/e2e-runtime.sh),
including the expired-offer check. See the
[fresh installation requirements](../../docs/participant.md#connector-security-update) for
existing installations.
