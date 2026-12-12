# Local Kubernetes deployment

Run an operator, a provider, and a consumer on Rancher Desktop using the
reusable Helm charts. The scripts also install one PostgreSQL cluster and
one persistent Vault with isolated databases, credentials, and secret mounts.
This environment is intended for local integration testing.

## Prerequisites

- Rancher Desktop with Kubernetes and its Traefik ingress controller enabled
- current Kubernetes context set to `rancher-desktop`
- Docker, `kubectl`, Helm 4.2.1, `jq`, and `openssl`
- enough memory for the operator and both participants
- access to the configured image and chart repositories

The scripts use [local.env.example](local.env.example). To use a custom copy,
export `TX_BOOTSTRAP_K8S_ENV_FILE` with its absolute path. The committed
credentials are for this local cluster only.

## Replace an older installation

**0.6.0 requires a fresh install.** The local startup script refuses
pre-0.6 application and infrastructure namespaces before applying changes.
Use a fresh dedicated cluster and a clean checkout, or retire the old demo
first. See the [security review](../../docs/security.md).

1. Confirm the context with `kubectl config current-context` and inspect
   `helm list -A` and `kubectl get pvc -A`. Preserve audit records and
   quiesce writes before backing up all databases, Vault storage, catalog
   volumes, Secrets, recovery material and the private `.generated/` directory.
   Encrypt the backups and test recovery offline.
2. On a dedicated, disposable cluster only, use the
   [destructive reset](#stop-or-reset) from the old checkout if the old
   installation can be discarded. A normal stop retains old storage.
3. Start from the new `local.env.example` without old generated files,
   credentials or image overrides. Follow [Start and inspect](#start-and-inspect)
   and enroll participants again.

## Start and inspect

Run from the repository root:

```sh
deploy/local_k8s/scripts/up.sh
```

The script provisions infrastructure, builds local images, installs the
applications, and runs verification. Inspect or repeat the checks with:

```sh
deploy/local_k8s/scripts/status.sh
deploy/local_k8s/scripts/verify.sh
```

## Access and configuration

Hostnames and DIDs use `nip.io` names for `LOCAL_K8S_INGRESS_IP`. Unless your
environment file sets it, the first installation reads the address of Rancher
Desktop's Traefik service and keeps it in `.generated/ingress-ip` until
`down.sh --volumes`. Host-side checks connect through
`LOCAL_K8S_INGRESS_CONNECT_IP`, which defaults to `127.0.0.1` for Rancher
Desktop's port forwarding.

Rancher Desktop can assign its VM a new address after a restart. The
participants then no longer reach each other, and `verify.sh` reports the old
and new address. To keep the data, add the old address in the VM until
its next restart. For disposable installations, see [Stop or reset](#stop-or-reset).

```sh
rdctl shell sudo ip addr add <old address>/32 dev vznat
```

Generated values and credentials are stored under the ignored `.generated/`
directory. TLS is disabled locally; configure real DNS and TLS for other
clusters.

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

Vault automatically unseals using a key stored in the same cluster. This
convenience, single-instance infrastructure, and local storage are for local
tests. A deployed environment needs its own backup, availability, TLS, secret
management, and Vault unsealing arrangements.
