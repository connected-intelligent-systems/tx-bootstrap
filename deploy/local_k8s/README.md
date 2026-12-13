# Local Kubernetes deployment

The local scripts deploy one operator and two participants using the Helm
charts. CloudNativePG manages one PostgreSQL cluster. Each role has
separate databases and a separate mount in a shared Vault.

> **Use an isolated cluster.** The demo uses HTTP and shared credentials.
> Both participant portals grant administrator access without authentication.
> Restrict access to Traefik. The console requires `OPERATOR_CONSOLE_API_KEY`
> from the local environment file.

## Prerequisites

- Rancher Desktop with Kubernetes, Traefik and the Docker engine enabled
- Current Kubernetes context and Docker engine pointing to Rancher Desktop
- Docker, `kubectl`, Helm, `jq` and `openssl`
- Access to the image and chart repositories and DNS resolution for `nip.io`

The scripts default to [local.env.example](local.env.example) and the
`rancher-desktop` context. Set `TX_BOOTSTRAP_K8S_ENV_FILE` to the absolute
path of a custom copy if needed. If you have an older installation,
[retire it first](#replace-an-older-installation).

## Start and inspect

Confirm the target context and run from the repository root.

```sh
kubectl config current-context
deploy/local_k8s/scripts/up.sh
```

`up.sh` provisions infrastructure, builds local images, installs the
applications and prints their URLs after verification. To inspect the
deployment or repeat the smoke checks, run the following commands.

```sh
deploy/local_k8s/scripts/status.sh
deploy/local_k8s/scripts/verify.sh
```

The smoke checks cover service health, DID resolution, portal APIs and
catalogs. For a full negotiation and transfer test, use
[Local Compose](../../docs/local-deployment.md#start-and-verify).

## Access and configuration

Generated values and credentials live under `deploy/local_k8s/.generated/`.
Protect this directory. The local Vault stores its unseal key in the cluster
for automatic restarts.

Unless you set `LOCAL_K8S_INGRESS_IP`, the first installation reads Traefik's
address and saves it in `.generated/ingress-ip`. The `nip.io` hostnames in
DIDs depend on this address. `LOCAL_K8S_INGRESS_CONNECT_IP` defaults to
`127.0.0.1` for host-side checks only. It does not restrict ingress access.

If the VM address changes after a restart, run `verify.sh` and compare the
saved address with Traefik's current address. Restore the original address
for an existing deployment. A disposable demo can be [reset](#stop-or-reset)
to generate new identities.

## Replace an older installation

Keep 0.6.0 storage when updating to 0.7.0. Releases through 0.5.4 require empty storage. `up.sh` checks the four `tx-*` namespaces
listed below before changing infrastructure. It refuses to reuse any of
them without the 0.6 storage label.

1. Inspect `helm list -A` and `kubectl get pvc -A`. Follow the
   [backup and replacement procedure](../../docs/security.md#replace-an-affected-deployment).
   Include Kubernetes Secrets and the private `.generated/` directory.
2. Use a fresh cluster or, on a dedicated disposable cluster, run the
   [destructive reset](#stop-or-reset) from the old checkout.
3. Use a clean checkout and new environment file. [Start the stack](#start-and-inspect)
   and enroll participants again.

## Stop or reset

Remove application releases while keeping PostgreSQL and Vault data:

```sh
deploy/local_k8s/scripts/down.sh
```

**Destructive reset.** This command deletes the entire `tx-operator`,
`tx-provider`, `tx-consumer`, `tx-infra` and `cnpg-system` namespaces,
including persistent claims. It also uninstalls the CloudNativePG operator.
Run it only on a dedicated local cluster after verifying backups and
confirming no other workloads depend on those resources.

```sh
deploy/local_k8s/scripts/down.sh --volumes
```
