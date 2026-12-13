# Helm charts

The charts deploy operator and participant applications to Kubernetes 1.27 or
newer. They require externally managed PostgreSQL and Vault.

| Chart       | Guide                                      | Published OCI reference                                                                    |
| ----------- | ------------------------------------------ | ------------------------------------------------------------------------------------------ |
| Operator    | [Operator chart](operator/README.md)       | `oci://ghcr.io/connected-intelligent-systems/tx-bootstrap-charts/tx-bootstrap-operator`    |
| Participant | [Participant chart](participant/README.md) | `oci://ghcr.io/connected-intelligent-systems/tx-bootstrap-charts/tx-bootstrap-participant` |

For a complete local installation, use
[Local Kubernetes](../local_k8s/README.md).

## Before installation

Keep existing 0.6.0 storage for 0.7.0. To replace a deployment through
0.5.4, start with [empty storage](../../docs/security.md#replace-an-affected-deployment).
The chart hooks initialize schemas. They cannot migrate a pre-0.6 stack.

1. [Provision PostgreSQL databases](../database/README.md) and Vault secrets.
2. Create the namespace and the existing Kubernetes Secret required by the
   chart. Secrets must exist before the migration hooks run.
3. Prepare an environment-owned values file with identity, public endpoints,
   authentication, ingress, TLS, and storage settings.
4. Review image versions, resources, and network policies for your platform.

The chart-specific guides list required Secret keys. Their `values.yaml`
files provide the complete settings reference. Do not commit real credentials.

Both charts use non-root containers with restricted security contexts. When
replacing an image, check that its user and group match the configured
`securityContext`.

## Build the images

From the matching source checkout, sign in to a registry accessible to
your nodes. Run this command once per release with Docker Buildx and jq.

```sh
./build-images.sh --registry registry.example.org/myteam
```

This pushes the seven default linux/amd64 application images and writes
`.generated/images.yaml` with their digests. Both charts accept the same
file. Supply it **after** your deployment-specific values. For example,
after completing the prerequisites, install the participant with Helm 4.

```sh
helm upgrade --install participant deploy/helm/participant \
  --namespace tx-participant \
  -f /path/to/participant-values.yaml -f .generated/images.yaml \
  --rollback-on-failure --wait=legacy --wait-for-jobs --timeout 15m
```

If your registry requires authentication, configure an existing pull secret
in the release namespace in your deployment-specific values.

```yaml
imagePullSecrets:
  - name: registry-credentials
```

For clusters with preloaded images, run `./build-images.sh` without a
registry and load those images into the runtime on **every eligible node**.
The chart defaults use `localhost/tx-bootstrap-*`, the chart's app version
and `pullPolicy: Never`. Registry builds set `IfNotPresent` for those images.
Other components keep their upstream image settings. See
[build options](../README.md#build-application-images) for single-role
builds and the optional S3 data plane.

## Versions

Charts and repository-owned images share the stack version in
[`VERSION`](../../VERSION). Use an exact [release version](../../docs/versioning.md)
for OCI charts. For unreleased commits, install the chart from the checkout.

For example, inspect a published chart matching your checkout:

```sh
helm show chart \
  oci://ghcr.io/connected-intelligent-systems/tx-bootstrap-charts/tx-bootstrap-operator \
  --version "$(cat VERSION)"
```

Run from the repository root and confirm that version has been published.
When installing from OCI, add the same `--version` option. If packages are
private, authenticate to GHCR or make them public for anonymous installation.

The chart version selects the templates. Keep the matching generated image
values for rollbacks. A digest takes precedence over a tag.

## Helm compatibility

The installation commands in these guides target Helm 4.2.1, matching CI.
They use `--wait=legacy` because completed migration hooks are removed after
success. With Helm 3, replace `--rollback-on-failure --wait=legacy` with
`--atomic --wait`.

Network policies, availability, and scaling depend on your cluster and external
services. Validate them for your environment before increasing replica counts.
