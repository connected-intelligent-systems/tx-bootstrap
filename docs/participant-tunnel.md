# Participant tunnel

Use the optional operator tunnel when a participant cannot accept inbound
internet connections. A shared ingress forwards public HTTPS traffic through
Headscale/Tailscale to the participant, which terminates TLS with its own
certificate. Outbound dataspace traffic uses the internet as usual.

```text
Public HTTPS → operator tunnel ingress → participant tunnel node
             → participant TLS endpoint → public gateway
```

The participant keeps a publicly resolvable DID and works with directly hosted
participants. Moving to another ingress can preserve the DID if the public
hostname stays the same.

## Participant

The operator provides a single-use enrollment key and these settings, either
with the invitation or from the console's **Tunnel** tab:

```dotenv
HEADSCALE_URL=https://headscale.example.org
TAILNET_HOSTNAME=bpnl000000000001
PARTICIPANT_PUBLIC_HOST=bpnl000000000001.tunnel.example.org
PARTICIPANT_DID_HOST=bpnl000000000001.tunnel.example.org
```

Invitation keys expire after 7 days by default; keys issued for immediate
deployment expire after 15 minutes. An expired key does not disconnect an
already enrolled node.

For Compose, add the settings to your participant environment file. Store the
key in `secrets/tailnet-authkey` with file mode 600, or set
`TAILNET_AUTHKEY_FILE` to its path. Use the tunnel-enabled participant package,
replacing `VERSION` with the version of the checkout used to
[build your participant images](../deploy/README.md#build-application-images).
Run from the checkout or adjust the path to the generated file.

```sh
docker compose --env-file /path/to/participant.env --env-file .generated/images.env \
  -f oci://ghcr.io/connected-intelligent-systems/tx-bootstrap-participant-tunnel:VERSION \
  up -d --wait
```

The default key path is relative to the Compose project directory. The
[override manifest](../deploy/compose/participant.tailnet.override.yaml)
provides the full settings reference. For Kubernetes, use the
[participant chart's tunnel settings](../deploy/helm/participant/README.md#operator-tunnel).

Keep the `tailnet-state` and `tailnet-tls-acme` volumes across Compose
restarts. They store the node identity and certificate. A new node needs
a fresh enrollment key.

The participant requests its first certificate after the operator approves
the route. Until then the TLS service can report healthy while waiting.
Allow outbound HTTPS to the public hostname. Set `TAILNET_ACME_EMAIL` for
the contact address or `TAILNET_ACME_CA_SERVER` for a different authority.

On the Compose `public` network, the public hostname must resolve to the
operator's ingress. Keep the gateway's role-scoped aliases (`<role>-did`
and `<role>-public`). Set `TAILNET_FORWARD_HOST` to use another internal
gateway alias.

The portal, management APIs, Vault, and PostgreSQL remain private.

## Operator

The tunnel needs an externally managed Headscale server, a public ingress
host, and the console's authenticated routing endpoint. The operator console's
integration targets Headscale 0.29.8.

### Headscale requirements

- An HTTPS endpoint reachable by the console, ingress, and participants.
- Relay connectivity for participants that cannot connect directly.
- Participant IPv4 addresses within Headscale's `100.64.0.0/10` range.
- An API key for the console and a tagged ingress enrollment key.
- A policy that permits only ingress-to-participant traffic on TCP 18443.

For the default tags, the policy is:

```json
{
  "tagOwners": {
    "tag:txb-ingress": [],
    "tag:txb-participant": []
  },
  "grants": [
    {
      "src": ["tag:txb-ingress"],
      "dst": ["tag:txb-participant"],
      "ip": ["tcp:18443"]
    }
  ]
}
```

The [local Headscale configuration](../deploy/local_compose/tunnel/headscale.compose.yaml)
is a working example; it also permits the HTTP-only port used by local tests.

### Deploy

Configure the console first. Inject the administrative `HEADSCALE_API_KEY`
from your secret manager. For Kubernetes, see the
[operator chart](../deploy/helm/operator/README.md#optional-tunnel-enrollment).

```dotenv
HEADSCALE_ENABLED=true
HEADSCALE_URL=https://headscale.example.org
HEADSCALE_PARTICIPANT_DOMAIN=tunnel.example.org
```

1. Generate a **separate** random routing token of at least 32 non-whitespace
   characters. Set `HEADSCALE_ROUTING_API_KEY` on the console and
   `TUNNEL_ROUTING_API_KEY` on the ingress to this value. Never give the
   ingress the Headscale admin key.
2. Prepare the public ingress host with TCP 80/443 and UDP 41641 reachable.
   Point the tunnel zone and its wildcard DNS record to this host.
3. Copy [tunnel.env.example](../deploy/compose/tunnel.env.example) to `.env`
   in your deployment directory. Set the Headscale URL, tunnel domain,
   public IPv4 address and UDP port. Set `TUNNEL_ROUTING_API_URL` to
   `https://<console-host>/api/network/tunnel-routes`. The ingress must
   reach this endpoint independently of the participant tunnel.
4. Store the ingress enrollment key at `secrets/ingress-authkey` with mode 600. From the deployment directory run the following command, replacing
   `VERSION` with a published version.

```sh
docker compose \
  -f oci://ghcr.io/connected-intelligent-systems/tx-bootstrap-tunnel:VERSION \
  up -d --wait
```

Keep the `tunnel-node-state` volume to preserve enrollment. The
[ingress](../deploy/compose/tunnel.compose.yaml) refreshes approved routes
every five seconds. If the console is unreachable or returns invalid routes,
the ingress blocks new connections until it receives valid routes. Keep
the issuer and onboarding endpoints available through their own HTTPS ingress.

### Manage access

Select **Publish through the operator tunnel** when creating a participant to
include a key in the invitation. Use the participant's **Tunnel** tab to check
connection state, issue a replacement key, or revoke access. The participant
needs a verified BPN before enrollment.

Keys are shown only once. If a key is lost or expires before use, revoke the
enrollment and issue a new one. Rejecting or
[revoking](operator.md#revoke-a-participant) a participant also triggers
tunnel revocation. Offline nodes are flagged as stale after 7 days by default; they
are not automatically deleted just for being offline.

If key creation is interrupted, reconciliation releases the abandoned
reservation after at least a minute. Check the audit history and issue a
replacement with a new deployment ID.

### Trust and certificates

Public traffic stays encrypted through the ingress until it reaches the
participant. The operator can observe connection metadata, block traffic, and
control DNS for its tunnel zone. TLS passthrough does not remove that DNS
trust relationship.

Participants obtain individual certificates, so their certificate authority's
issuance limits apply across the shared domain. Account for those limits when
onboarding many participants.

## Local tunnel mode

The local demo tunnels the consumer and leaves the provider directly
reachable. Start with empty demo storage. Switching modes changes the
consumer DID. If switching, [back up](local-deployment.md#back-up-local-volumes)
and [reset the old demo](local-deployment.md#stop-or-reset) with its original
settings first.

```sh
(
  set -e
  export TX_BOOTSTRAP_TUNNEL=1
  deploy/local_compose/scripts/up.sh
  deploy/local_compose/scripts/bootstrap.sh
  deploy/local_compose/scripts/e2e.sh
  deploy/local_compose/scripts/down.sh
)
```

Local mode uses HTTP and a throwaway Headscale without public DNS or real
certificates. To test TLS passthrough and certificate issuance with a local
ACME server, run:

```sh
deploy/local_compose/tunnel/smoke.sh
```

The smoke test requires Docker with `/dev/net/tun` and outbound internet
access. A public deployment still needs verification with its actual DNS,
certificate authority, and network configuration.
