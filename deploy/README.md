# Deployment options

| Target                      | Start here                                   |
| --------------------------- | -------------------------------------------- |
| Local Docker demo           | [Local Compose](../docs/local-deployment.md) |
| Rancher Desktop Kubernetes  | [Local Kubernetes](local_k8s/README.md)      |
| Your own Kubernetes cluster | [Helm charts](helm/README.md)                |
| Your own Docker host        | Reusable Compose applications below          |

The local environments supply PostgreSQL and Vault. Reusable Compose
applications and Helm charts require those services from your platform,
including their credentials, storage, and backups.

Keep existing 0.6.0 storage when updating to 0.6.1. For releases through
0.5.4, [start with empty storage](../docs/security.md#replace-an-affected-deployment).

## Reusable Compose applications

Use Docker Compose 2.34.0 or newer for OCI packages.

| Artifact under `ghcr.io/connected-intelligent-systems/` | Purpose                              |
| ------------------------------------------------------- | ------------------------------------ |
| `tx-bootstrap-operator`                                 | Operator services                    |
| `tx-bootstrap-participant`                              | One participant                      |
| `tx-bootstrap-participant-tunnel`                       | Participant with the tunnel override |
| `tx-bootstrap-tunnel`                                   | Operator's shared tunnel ingress     |

Choose a [published version](../docs/versioning.md). Published packages
pin images by digest. When deploying from source, supply the application
images in your environment file, including the
[participant connector images](../docs/participant.md#connector-images).

1. [Provision databases and restricted roles](database/README.md).
2. Configure Vault and the secrets described below.
3. Set identity, public endpoint, authentication, database, and image settings
   in a deployment-owned environment file.
4. Configure HTTPS ingress and private administrative access.

The source manifests list the configuration settings.

- [Operator application](compose/operator.compose.yaml)
- [Participant application](compose/participant.compose.yaml)
- [Tunnel setup](../docs/participant-tunnel.md)

To validate and start an operator from source, run these commands from the repository root.

```sh
docker compose --env-file /path/to/operator.env \
  -f deploy/compose/operator.compose.yaml config --quiet
docker compose --env-file /path/to/operator.env \
  -f deploy/compose/operator.compose.yaml up -d --wait
```

To use a published package, replace the manifest path with
`oci://ghcr.io/connected-intelligent-systems/tx-bootstrap-operator:VERSION`,
using an actual published version in place of `VERSION`. Participant packages
work the same way.

## Vault setup

Initialize Vault before starting the applications. Supply `VAULT_URL`
and a scoped `VAULT_TOKEN`. Each operator and participant needs isolated
KV v2 storage. The Compose manifests use `/v1/secret`, so give each role
its own Vault endpoint or override **all** relevant Vault paths. The Helm
charts expose `vault.apiSecretPath`.

Store each value in the `content` field. Check these aliases and keys before
onboarding.

| Role        | Vault entries                                                                                                                     |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Operator    | `password`, `mgmt-api-key`, `edc.datasource.didentry.user`, `edc.datasource.didentry.password` and the configured AES key aliases |
| Participant | `password`, the configured AES key alias and the IdentityHub initialization key (default `super-user-apikey`)                     |

When the console creates an issuer context, it reads IssuerService's
`super-user-apikey` from Vault. For an existing context it can use the
issuer API key. Keep the BDRS credentials in Vault consistent with the
database and console settings.

AES aliases must contain base64-encoded 16-, 24-, or 32-byte keys. Keep those
keys stable across restarts. Changing them requires re-encryption of stored
data. The `*_ENCRYPTION_STRICT` settings default to `true`.

## Public and private access

Publish only the required [operator](../docs/operator.md#public-and-administrative-access)
and [participant](../docs/participant.md#public-and-private-access) routes.
Keep management APIs and infrastructure private. Participant portals require
an authentication proxy. Machine clients use scoped tokens through the portal
backend's API.

The applications create their public Docker networks by default. If your
platform owns the network, add an override. For a participant:

```yaml
networks:
  public:
    external: true
```

Use `edge` for the operator. Set the network name through
`PARTICIPANT_PUBLIC_NETWORK` or `OPERATOR_EDGE_NETWORK`.

For other platform settings, supply your own Compose override. Plan resource
limits, persistent storage, monitoring, and recovery for your environment.
