#!/usr/bin/env bash
# Build the application images from this checkout. Only --registry enables a push.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
version=$(cat "$root/VERSION")
role=all
registry=
output="$root/.generated"
s3=false

usage() {
    cat <<'HELP'
Usage: ./build-images.sh [--role operator|participant|all] [--s3]
                         [--registry HOST[:PORT][/PROJECT]] [--output DIR]

Build linux/amd64 images tagged with VERSION. By default, load them into
Docker without pushing. --registry builds and pushes to your registry instead.
--s3 selects the S3 data plane instead of the standard data plane.
Write images.env for Compose and images.yaml for Helm to .generated/ or DIR.
HELP
}
fail() { echo "$*" >&2; exit 1; }

while (( $# )); do
    case "$1" in
        --role|--registry|--output)
            [[ -n "${2:-}" && "$2" != -* ]] || fail "Missing value for $1"
            case "$1" in
                --role) role=$2 ;;
                --registry) registry=$2 ;;
                --output) output=$2 ;;
            esac
            shift 2 ;;
        --s3) s3=true; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; fail "Unknown option: $1" ;;
    esac
done

[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || fail "Invalid VERSION"
case "$role" in
    operator) [[ $s3 == false ]] || fail "--s3 requires a participant build" ;;
    participant|all) ;;
    *) fail "Unknown role: $role" ;;
esac
if [[ -n $registry ]]; then
    # Require an explicit registry host to prevent implicit Docker Hub pushes.
    host=${registry%%/*}
    [[ $host == localhost || $host == *.* || $host == *:* ]] || fail "Specify a registry host with a domain or port"
    [[ $registry =~ ^[a-z0-9][a-z0-9.-]*(:[0-9]+)?(/[a-z0-9]+([._-]+[a-z0-9]+)*)*$ ]] || fail "Invalid registry path: $registry"
    command -v jq >/dev/null || fail "Install jq to read Buildx image digests"
fi
docker buildx version >/dev/null
mkdir -p "$output"
work=$(mktemp -d "$output/.build.XXXXXX")
trap 'rm -rf "$work"' EXIT
# Replace the output files only after all selected builds have succeeded.
build() {
    local key=$1 variable=$2 image=$3 app=$4 target=${5:-}
    local repo="${registry:-localhost}/tx-bootstrap-$image" digest= policy=Never
    local args=(--platform linux/amd64 --file "$root/apps/$app/Dockerfile" --tag "$repo:$version")
    if [[ -n $target ]]; then args+=(--target "$target"); fi
    if [[ -n $registry ]]; then
        docker buildx build "${args[@]}" --push --metadata-file "$work/$image.json" "$root"
        digest=$(jq -er '."containerimage.digest"' "$work/$image.json")
        [[ $digest =~ ^sha256:[a-f0-9]{64}$ ]] || fail "Missing registry digest for $image"
        policy=IfNotPresent
        printf '%s=%s@%s\n' "$variable" "$repo" "$digest" >> "$work/images.env"
    else
        docker buildx build "${args[@]}" --load "$root"
        printf '%s=%s:%s\n' "$variable" "$repo" "$version" >> "$work/images.env"
    fi
    cat >> "$work/images.yaml" <<VALUES
$key:
  image:
    repository: "$repo"
    tag: "$version"
    digest: "$digest"
    pullPolicy: $policy
VALUES
}

if [[ $role != participant ]]; then
    build operatorConsole OPERATOR_CONSOLE_IMAGE operator-console operator-console
    build operatorOnboarding OPERATOR_ONBOARDING_SERVICE_IMAGE operator-onboarding-service operator-onboarding-service
fi
if [[ $role != operator ]]; then
    build participantInit PARTICIPANT_INIT_IMAGE participant-init participant-init
    build portal PARTICIPANT_PORTAL_BACKEND_IMAGE participant-portal-backend participant-portal
    build federatedCatalog FEDERATED_CATALOG_IMAGE federated-catalog federated-catalog
    build controlPlane EDC_CONTROLPLANE_IMAGE edc-controlplane edc-controlplane
    if [[ $s3 == true ]]; then
        build dataPlane EDC_DATAPLANE_IMAGE edc-dataplane edc-dataplane s3
    else
        build dataPlane EDC_DATAPLANE_IMAGE edc-dataplane-base edc-dataplane base
    fi
fi
mv "$work/images.env" "$output/images.env"
mv "$work/images.yaml" "$output/images.yaml"
printf 'Compose: %s/images.env\nHelm: %s/images.yaml\n' "$output" "$output"
