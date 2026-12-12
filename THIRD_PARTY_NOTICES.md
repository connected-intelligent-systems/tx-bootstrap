# Third-party notices

This list covers the tx-bootstrap distribution. Individual images and
deployment packages use different subsets. An image reference in a deployment
file identifies a separate distribution with its own terms.

## Eclipse Tractus-X

- [Tractus-X EDC 0.12.3](https://github.com/eclipse-tractusx/tractusx-edc/tree/0.12.3)
  supplies the runtime images and the [control-plane API](https://eclipse-tractusx.github.io/tractusx-edc/openapi/control-plane-api/0.12.3/control-plane.yaml).
  Policy classes come from [PR 2668](https://github.com/eclipse-tractusx/tractusx-edc/pull/2668).
  See [changes by DFKI](NOTICE.md), the [original notice](licenses/Tractus-X-NOTICE.txt)
  and the [Apache License 2.0](licenses/Apache-2.0.txt). The EDC images also
  retain the upstream files in `/app`, including `DEPENDENCIES`.
- The stack references [IdentityHub and IssuerService](https://github.com/eclipse-tractusx/tractusx-identityhub/blob/v0.5.0/NOTICE.md)
  and the [BPN DID Resolution Service](https://github.com/eclipse-tractusx/bpn-did-resolution-service/blob/0.7.0/NOTICE.md).
  Eclipse Tractus-X uses Apache-2.0 for code and
  [CC BY 4.0](licenses/CC-BY-4.0.txt) for non-code material.

## JSON-LD documents

The participant portal and federated catalog keep local copies of contexts
for offline resolution. File names and formatting may differ. The original
authors retain their rights. Sources include Eclipse Tractus-X EDC, the
Eclipse Dataspace Components project, the Dataspace Protocol and Catena-X.
The [EDC 0.15.1 documents](https://github.com/eclipse-edc/Connector/tree/v0.15.1/extensions/common/json-ld/src/main/resources/document)
match the bundled DSP and EDC JSON content. See the [EDC notice](licenses/EDC-NOTICE.txt)
and [Apache-2.0](licenses/Apache-2.0.txt). The
[Catena-X policy repository](https://github.com/catenax-eV/cx-odrl-profile)
provides the [Catena-X credits](licenses/Catena-X-NOTICE.txt),
[CC BY 4.0](licenses/CC-BY-4.0.txt) for non-code and Apache-2.0 for code.

| Document                 | Source                                                                                                                                        |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Tractus-X authentication | [Tractus-X EDC](https://github.com/eclipse-tractusx/tractusx-edc/blob/0.12.3/core/json-ld-core/src/main/resources/document/tx-auth-v1.jsonld) |
| ODRL profile             | [Tractus-X EDC](https://github.com/eclipse-tractusx/tractusx-edc/blob/0.12.3/core/json-ld-cx/src/main/resources/document/cx-odrl.jsonld)      |
| Dataspace Protocol       | [DSP 2025-1](https://w3id.org/dspace/2025/1/context.jsonld)                                                                                   |
| EDC query vocabulary     | [EDC](https://w3id.org/edc/dspace/v0.0.1)                                                                                                     |
| Catena-X policy          | [Catena-X](https://w3id.org/catenax/2025/9/policy/context.jsonld)                                                                             |

The portal also includes material copied from the
[ODRL JSON-LD context](https://www.w3.org/ns/odrl.jsonld).
Copyright © World Wide Web Consortium. The local copy uses the same JSON
content with local formatting. See the [W3C license](licenses/W3C-2023.txt).

## Web applications

Each production web build supplies `/licenses.json`. Its package entries
refer to the numbered texts in the same file, starting at zero.
This includes JavaScript bundled from development dependencies.

- [Geist](licenses/Geist-OFL.txt) by the Geist Project Authors and
  [Roboto](licenses/Roboto-OFL.txt) by the Roboto Project Authors use the
  SIL Open Font License 1.1. The applications distribute Fontsource files.
- The [supplemental notices](licenses/browser/) cover packages whose npm
  archives omit a standalone license. Sources include uiw's
  [CodeMirror](https://github.com/uiwjs/react-codemirror/blob/990500ad9ae72400272c873df3ae061860ff00c2/LICENSE),
  [React Markdown Preview](https://github.com/uiwjs/react-markdown-preview/blob/68903f60870467870c9ebe8cc585772fc0282290/LICENSE)
  and [React MD Editor](https://github.com/uiwjs/react-md-editor/blob/40c69066bdfeaaf1bb11e8c97d2219b8d82c777b/LICENSE),
  [boolbase](https://github.com/fb55/boolbase/blob/master/LICENSE),
  [format](https://github.com/samsonjs/format/blob/4f898096759776b7c84fa7a25b13c923dadfe46e/format.js),
  [remark-github-blockquote-alert](https://github.com/jaywcjlove/remark-github-blockquote-alert/blob/main/LICENSE)
  and [toggle-selection](https://github.com/sudodoki/toggle-selection/blob/gh-pages/LICENSE).
- Short Unique ID, copyright (c) 2018–2025
  [Short Unique ID Contributors](https://github.com/jeanlescure/short-unique-id/#contributors-),
  uses [Apache-2.0](licenses/Apache-2.0.txt).

## Node.js services

The runtime images retain installed packages under `/app/node_modules`.
The pg-types and pgpass packages include their MIT terms in their READMEs.
For abstract-logging 2.0.1, see the [bundled MIT text](licenses/abstract-logging.txt)
and [James Sumners' license](https://jsumners.mit-license.org/).

## Python dependencies

The federated catalog includes [frozendict 2.4.7](https://pypi.org/project/frozendict/2.4.7/)
under the [GNU LGPL v3](licenses/LGPL-3.0.txt) with the accompanying
[GNU GPL v3](licenses/GPL-3.0.txt). It loads the library as a separate
Python package. Its source is in the image under
`/app/.venv/lib/python3.12/site-packages/frozendict`. Users may modify or
replace it with an interface-compatible version and debug those changes.

[certifi 2026.10.23](https://pypi.org/project/certifi/2026.10.23/) uses
[MPL 2.0](licenses/MPL-2.0.txt). The unmodified Python source and certificate
bundle are in the same site-packages directory under `certifi`.
Installed dependencies also carry their own package metadata and notices.
