# Operator services

The operator console manages invitations, connector setup and access.
Participant portals use the public onboarding service. IdentityHub and
IssuerService manage issuer identity and credentials. The Business Partner
DID Resolution Service (BDRS) maps business partner numbers (BPNs) to DIDs.

## Deploy

For a complete demo, follow [Local Compose](local-deployment.md). The local
console is at <http://localhost:39080> and the onboarding API is at
<http://localhost:39085/api>.

For a reusable deployment, provision PostgreSQL and Vault first, then configure
the [Compose application](../deploy/README.md) or
[operator Helm chart](../deploy/helm/operator/README.md).

When replacing an older installation, [start with a new issuer](security.md#replace-an-affected-deployment)
and re-enroll participants.

## Onboard a participant

1. Create the participant in the operator console and confirm its assigned
   BPN and verification details.
2. Share the registration token securely with the participant. If needed,
   select **Publish through the operator tunnel** to include tunnel settings.
3. The participant starts its connector and portal using the assigned BPN and
   registration token.
4. Once the BPN is verified and connector endpoints have been submitted, the
   operator services prepare directory and issuer state automatically. The
   participant portal requests credentials from its own Identity Hub.
5. If setup fails, review the failed checks in the console, correct the
   endpoints or configuration, and retry.

You can reject an invitation until connector setup is queued. After that, use
**Revoke**, even if setup failed. The participant may already have access.

## Revoke a participant

Once automatic connector setup has finished, select **Revoke**, enter a
reason and confirm the participant's BPN. For API access, send a
`POST /api/admin/participants/{id}/revoke` request with a JSON body like
`{"reason":"Access ended","confirmBpn":"BPNL00000003AYRE"}`.

The console marks the participant `REVOKED` and starts cleanup.

1. It replaces the holder DID at the issuer to block new credential requests.
   Keep anonymous issuance disabled (`edc.issuance.anonymous.allowed` unset
   or `false`).
2. It revokes issued credentials via the issuer's status list. A pending
   issuance can still finish, so the console waits for issuance to settle
   and checks again at least a minute after revocation.
3. It removes the BPN from BDRS and the public directory.
4. If the participant uses a tunnel, the network reconciler revokes enrollment.

The console retries unfinished steps every 30 seconds. For **Revocation
incomplete**, fix the reported error and select **Retry revocation**.
Confirm **Revocation completed** in the audit history.

Other connectors may cache credential status until their next check.
Existing agreements remain. Providers can terminate running transfers in
their own connectors.

### Readmit a participant

Select **Readmit** on the revocation banner and confirm the reason and BPN.
The API accepts `POST /api/admin/participants/{id}/readmit` with the same
fields as revocation.

The console restores the BDRS entry and holder DID, then returns the case to
**Ready for participant** with a new credential request ID. If readmission
fails, the participant stays revoked. Resolve the error and retry.

Revoked credentials stay revoked. The portal monitors the onboarding
case, removes revoked credentials and requests new ones after readmission.
Participants without a portal must remove the revoked credentials from their
wallet before requesting replacements. Tunnel users need a new enrollment key.

## Public and administrative access

Expose the onboarding API and issuer gateway through HTTPS.

| Route                                        | Purpose                |
| -------------------------------------------- | ---------------------- |
| `/api/onboarding-cases*`                     | Participant onboarding |
| `/api/network/participants`                  | Participant directory  |
| `/.well-known/did.json` and issuer DID paths | Identity resolution    |
| `/statuslist/*`                              | Credential status      |
| `/api/issuance/*`                            | Credential issuance    |
| `/api/directory/*`                           | BPN-to-DID lookup      |
| `/.well-known/api/*`                         | Service discovery      |

Route both onboarding cases and the participant directory to the
onboarding service. Set `ONBOARDING_DATASPACE_ADMIN_API_URL` to its
base URL including `/api`.

Share the full [registration token](participant.md#onboarding) with the
participant. The portal extracts the case ID and sends the enclosed
`participantToken` in the `x-participant-token` header for case requests.
Keep both tokens out of URLs and logs.

The issuer DID document advertises an `IssuerService` URL ending in
`/api/issuance/v1beta/participants/<issuer-BPN>` by default. In Compose,
set `ISSUER_ISSUANCE_URL` to the issuance **base URL** only, for example
`https://issuer.example.org/api/issuance`. The console appends the
`/v1beta/participants/<issuer-BPN>` suffix.

Every wallet must reach the status list URL in its credentials. Compose
uses `ISSUER_STATUSLIST_CALLBACK_ADDRESS` to override the default
`/statuslist` address. Helm derives it from `identity.issuerDidHost` and
`identity.useHttpsDidWeb`. Keep older addresses available while active
credentials reference them. See [wallet checks](security.md#protect-existing-wallet-credentials).

### Administrative access

Keep the console, BDRS management, issuer administration, Vault and
PostgreSQL private.

- In `api-key` mode, set `OPERATOR_CONSOLE_API_KEY`. The console keeps the
  key for the browser tab. Scripts send it in `x-api-key`.
- In `forwarded-header` mode, use a trusted proxy that overwrites incoming
  identity headers and blocks direct access to the console.

Local Compose uses `network` mode and loopback host ports. Local
Kubernetes uses an API key for the console.

## Optional tunnel enrollment

The console can issue and revoke participant tunnel keys through an external
Headscale server. This feature is disabled by default. Setup, invitation
lifetimes, and the **Tunnel** tab are covered in
[Participant tunnel](participant-tunnel.md#operator).

For all Compose settings, see the
[operator manifest](../deploy/compose/operator.compose.yaml). For application
build and test commands, see [Development](development.md).
