#!/usr/bin/env bash
# Exercise both output formats offline. Only builds are stubbed, never Helm or Compose.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
version=$(cat VERSION)
# Caller settings must not override the generated environment during verification.
unset OPERATOR_CONSOLE_IMAGE OPERATOR_ONBOARDING_SERVICE_IMAGE PARTICIPANT_INIT_IMAGE
unset EDC_CONTROLPLANE_IMAGE EDC_DATAPLANE_IMAGE PARTICIPANT_PORTAL_BACKEND_IMAGE FEDERATED_CATALOG_IMAGE
mkdir -p "$tmp/bin"
export CALLS="$tmp/calls"
cat > "$tmp/bin/docker" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
[[ "$1" == buildx ]]
[[ "$2" != version ]] || exit 0
[[ "$2" == build ]]
echo "$*" >> "$CALLS"
while (( $# )); do
    case "$1" in
        --file) test -f "$2" ;;
        --metadata-file)
            if [[ ${BAD_DIGEST:-} ]]; then echo '{}' > "$2"
            else printf '{"containerimage.digest":"sha256:%064d"}\n' 1 > "$2"; fi ;;
    esac
    shift
done
STUB
chmod +x "$tmp/bin/docker"
run_build() { PATH="$tmp/bin:$PATH" ./build-images.sh --output "$tmp" "$@"; }

check_render() {
    local chart=$1 env=$2 count=$3 policy=$4
    local expected="$tmp/$chart-expected"
    if [[ $chart == operator ]]; then
        grep '^OPERATOR_' "$tmp/images.env" | cut -d= -f2 | sort -u > "$expected"
    else
        grep -v '^OPERATOR_' "$tmp/images.env" | cut -d= -f2 | sort -u > "$expected"
    fi
    [[ $(wc -l < "$expected") -eq $count ]]
    helm template "$chart" "deploy/helm/$chart" -f "$tmp/images.yaml" > "$tmp/rendered"
    if [[ $policy == Never ]]; then
        # The bare chart must match the default local build, including hook jobs.
        helm template "$chart" "deploy/helm/$chart" > "$tmp/defaults"
        diff -u <(grep -E 'image: |imagePullPolicy:' "$tmp/defaults") \
                <(grep -E 'image: |imagePullPolicy:' "$tmp/rendered")
    fi
    awk -v policy="$policy" '
        $1=="image:" && /tx-bootstrap-/ {gsub(/"/,"",$2); print $2; getline; if ($1!="imagePullPolicy:" || $2!=policy) exit 1}
    ' "$tmp/rendered" | sort -u > "$tmp/helm"
    diff -u "$expected" "$tmp/helm"
    docker compose --env-file "deploy/local_compose/$env/.env.example" --env-file "$tmp/images.env" \
        -f "deploy/compose/$chart.compose.yaml" config --images | grep tx-bootstrap- | sort -u > "$tmp/compose"
    diff -u "$expected" "$tmp/compose"
}

run_build
[[ $(grep -c -- ' --load ' "$CALLS") == 7 ]]
if grep -q -- '--push' "$CALLS"; then exit 1; fi
grep -q -- ' --target base ' "$CALLS"
grep -Fxq "EDC_DATAPLANE_IMAGE=localhost/tx-bootstrap-edc-dataplane-base:$version" "$tmp/images.env"
check_render operator operator 2 Never
check_render participant provider 5 Never

: > "$CALLS"
run_build --registry registry.example.org:5000/team --s3
[[ $(grep -c -- ' --push ' "$CALLS") == 7 ]]
grep -q -- ' --target s3 ' "$CALLS"
[[ $(grep -Ec '=registry.example.org:5000/team/tx-bootstrap-.+@sha256:[0-9a-f]{64}$' "$tmp/images.env") == 7 ]]
check_render operator operator 2 IfNotPresent
check_render participant provider 5 IfNotPresent

cp "$tmp/images.env" "$tmp/previous.env"
cp "$tmp/images.yaml" "$tmp/previous"
if BAD_DIGEST=1 run_build --registry registry.example.org/team >/dev/null 2>&1; then exit 1; fi
cmp "$tmp/previous" "$tmp/images.yaml"
cmp "$tmp/previous.env" "$tmp/images.env"
if run_build --registry https://example.org >/dev/null 2>&1; then exit 1; fi
run_build --role operator
[[ $(wc -l < "$tmp/images.env") == 2 ]]
run_build --role participant
[[ $(wc -l < "$tmp/images.env") == 5 ]]
echo "Self-build configuration checks passed."
