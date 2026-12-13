# Participant data-plane images

Both [Dockerfile](Dockerfile) targets use the official Tractus-X EDC
`0.12.3` runtime JAR and update the underlying Alpine packages. The `base`
target is the default participant data plane. The `s3` target adds an
extension for S3 HTTP-pull using the existing authorization and token refresh.

Build from the repository root:

```sh
docker build --target base -t tx-bootstrap-edc-dataplane-base:local -f apps/edc-dataplane/Dockerfile .
docker build -t tx-bootstrap-edc-dataplane:local -f apps/edc-dataplane/Dockerfile .
```

The S3 build runs compatibility checks against the packaged runtime. CI
builds and scans both variants. Use `./build-images.sh --s3` from the repository
root to select the extension for your deployment.

See [S3 HTTP-pull](../../docs/s3-http-pull.md) for image selection, storage
credentials, and the supported transfer mode.
