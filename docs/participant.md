# Participant runtime

Each participant runs an Identity Hub wallet, EDC control and data planes,
a federated catalog, and a portal for onboarding and data exchange.

## Deploy

Use [Local Compose](local-deployment.md) for a complete provider/consumer demo.
For your own deployment, provision PostgreSQL and an isolated Vault, then use
the [Compose application](../deploy/README.md) or
[participant Helm chart](../deploy/helm/participant/README.md).

The initialization job prepares the wallet and connector keys automatically.
A migration job prepares the portal's PostgreSQL schema before startup.

## Connector security update

Use a [fresh installation](security.md#replace-an-affected-deployment)
when replacing a release through 0.5.4. **Do not attach an EDC 0.13.0 database to 0.12.3.**

### Connector images

Use matching tx-bootstrap images. Local scripts build them automatically.
For other deployments, [build your images](../deploy/README.md#build-application-images)
and use the generated Compose environment file or Helm values. These settings
select the connector images.

| Compose variable         | Helm setting         | Image                                                                                       |
| ------------------------ | -------------------- | ------------------------------------------------------------------------------------------- |
| `EDC_CONTROLPLANE_IMAGE` | `controlPlane.image` | `tx-bootstrap-edc-controlplane`                                                             |
| `EDC_DATAPLANE_IMAGE`    | `dataPlane.image`    | `tx-bootstrap-edc-dataplane-base` or `tx-bootstrap-edc-dataplane` for [S3](s3-http-pull.md) |

The [control plane](../apps/edc-controlplane/README.md) includes usage deadline
enforcement on top of EDC 0.12.3. The old `TRACTUSX_EDC_TAG` setting is obsolete.

### Custom deployments

- Use the participant BPN in credential URLs. If participants share a Docker
  network, give each wallet a unique hostname in
  `TX_EDC_IAM_IATP_CREDENTIALSERVICE_URL` and `EDC_IAM_STS_OAUTH_TOKEN_URL`.
- Keep the built-in catalog listener on port 8082 and the data plane control
  API on port 8083 private.
- A generic readiness check can pass while transfers fail with
  `No dataplane found`. From the Compose control plane network, check that
  `GET http://dataplane:8083/api/dataplane/control/v1/dataflows/check`
  returns HTTP 204.

## Onboarding

1. Ask the operator for an invitation and your assigned BPN.
2. Set `PARTICIPANT_BPN`, your public hostname and the operator endpoints.
   Put the full registration token in `ONBOARDING_REGISTRATION_TOKEN` or
   attach it in the portal after startup.
3. Start the stack and open the portal. It submits your DID and endpoints,
   waits for operator setup and requests credentials from the local wallet.
4. Once onboarding is active, use the portal to manage assets, discover
   data, negotiate contracts and transfer data.

To attach an invitation through the portal API, send
`POST /api/onboarding/attach` with `{"registrationToken":"<token>"}`.
If the operator replaces your token, attach the replacement even when
the case ID is unchanged. Keep the token secret.

## Main configuration

| Setting                                            | Purpose                                               |
| -------------------------------------------------- | ----------------------------------------------------- |
| `PARTICIPANT_BPN`                                  | Assigned BPN                                          |
| `PARTICIPANT_CONTEXT_ID`                           | Stable, unique connector context ID                   |
| `PARTICIPANT_PUBLIC_HOST`, `PARTICIPANT_DID_HOST`  | Public connector and DID hostnames; usually identical |
| `BPN_ISSUER`, `ISSUER_DID_HOST`, `BDRS_SERVER_URL` | Operator identity and directory endpoint              |
| `ONBOARDING_DATASPACE_ADMIN_API_URL`               | Operator onboarding API URL, including `/api`         |
| `ONBOARDING_REGISTRATION_TOKEN`                    | Registration token from the operator                  |
| `PARTICIPANT_PORTAL_AUTH_MODE`                     | `forwarded-header` for authenticated deployments      |

Use unique database names and credentials per participant. The
[database guide](../deploy/database/README.md) describes provisioning. The
[Compose manifest](../deploy/compose/participant.compose.yaml) is the full
reference for required database, Vault, image, and endpoint variables.

Public URLs default to HTTPS paths under `PARTICIPANT_PUBLIC_HOST`. If your
proxy uses different paths, override the `PUBLIC_*` settings, including
`PUBLIC_DATAPLANE_TOKEN_REFRESH_ENDPOINT`. Keep the trailing slash in
`PUBLIC_DATAPLANE_BASE_URL`.

## Public and private access

Expose the following public routes through HTTPS.

| Route                                         | Purpose                       |
| --------------------------------------------- | ----------------------------- |
| `/{BPN}/did.json` and `/.well-known/did.json` | Participant identity          |
| `/api/v1/dsp/*`                               | Dataspace Protocol            |
| `/api/public/*`                               | Authorized data transfer      |
| `/api/credentials/*`                          | Credential service            |
| `/.well-known/api/*`                          | Version and service discovery |

Keep the portal, management and wallet administration APIs, Vault, and
PostgreSQL on private networks. For participants without public ingress, use
the optional [operator tunnel](participant-tunnel.md).

The portal requires a trusted authentication proxy when using
`forwarded-header`. Set `PARTICIPANT_PORTAL_AUTH_HEADER` to the identity header
that the proxy overwrites. The local Compose demo supplies Basic Auth gateways.
Unauthenticated `none` mode grants administrator access and is suitable only
for isolated development.

## API access

Create scoped machine tokens under **Settings → API clients** in the portal.
Copy the token when you create or rotate it. It is shown only once. Send it in the authorization header.

```text
Authorization: Bearer txb_...
```

The participant API exposes the following paths.

| Path                            | Purpose                                                       |
| ------------------------------- | ------------------------------------------------------------- |
| `/api/management`               | Allowed EDC catalog, asset, contract, and transfer operations |
| `/api/federated-catalog/v1`     | Cached catalog search and read-only SPARQL                    |
| `/api/data/{transferProcessId}` | Access negotiated HTTP data with the `data:proxy` scope       |
| `/api/openapi.json`             | API contract, including each operation's required scope       |

The OpenAPI contract is available without a token on the machine gateway.
Other routes require the matching scope. Local machine API URLs are listed
in the [local guide](local-deployment.md#open-the-portals).

The data proxy handles transfer credentials and token refresh internally.
Additional paths, query parameters, methods, and bodies require the provider
asset to enable the corresponding HTTP proxy capabilities. Prefer this proxy
to retrieving the underlying endpoint and credentials directly.

Provider responses are untrusted content. The proxy replaces their browser
security headers with a sandbox policy, so a document opened in the browser
cannot run scripts. Loading a proxy response as a script, style sheet, worker,
or frame returns HTTP 403.

SPARQL queries are read-only. They require an outer `LIMIT`, time out after
the configured interval and cannot use `SERVICE` to query other endpoints.
Each catalog process handles one query at a time. A concurrent query
receives HTTP 503.

## API descriptions for shared data

A provider can attach an OpenAPI 3.x JSON or YAML description to an asset.
After a consumer receives access, the portal offers an interactive view bound
to that transfer's data proxy. Transfer credentials stay in the participant
backend. Uploaded server URLs and external references are removed.

For S3-backed assets, see [S3 HTTP-pull](s3-http-pull.md). Application build and
test commands are in [Development](development.md).
