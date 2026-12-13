#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

for command in npm uv docker helm git jq; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "Required verification command is unavailable: $command" >&2
    exit 1
  fi
done

npm run version:check
node scripts/check-licenses.mjs source
node scripts/check-licenses.mjs server
bash scripts/test-build-images.sh

# The 0.13.0 line is unpatched for CVE-2026-126086. Both runtime pins must
# match the distribution version covered by the participant API tests.
edc_version=$(node -p "require('./apps/participant-portal/server/src/openapi/participant-api.openapi.json')['x-upstream'].distributionVersion")
for plane in controlplane dataplane; do
  dockerfile="apps/edc-$plane/Dockerfile"
  if ! grep -Fq ":${edc_version}@sha256:" "$dockerfile"; then
    echo "Expected a digest-pinned Tractus-X EDC $edc_version in $dockerfile" >&2
    exit 1
  fi
done

npm run lint
npm run build
node scripts/check-licenses.mjs web
npm test

uv run --locked --project apps/federated-catalog \
  ruff check apps/federated-catalog/src apps/federated-catalog/tests
uv run --locked --project apps/federated-catalog \
  mypy apps/federated-catalog/src
uv run --locked --project apps/federated-catalog \
  pytest -q apps/federated-catalog/tests

bash -n build-images.sh
find apps deploy scripts -type f -name '*.sh' -print0 | while IFS= read -r -d '' script; do
  bash -n "$script"
done

# Publication also decodes the templates before interpolation.
for application in operator participant; do
  docker compose \
    -f "deploy/compose/$application.compose.yaml" \
    config --no-interpolate --no-env-resolution --no-consistency --quiet
done

docker compose \
  --env-file deploy/local_compose/local.env.example \
  -f deploy/local_compose/compose.yaml \
  config --quiet

for domain in operator provider consumer; do
  docker compose \
    --env-file deploy/local_compose/local.env.example \
    -f "deploy/local_compose/$domain/compose.yaml" \
    config --quiet
done

for chart in operator participant; do
  helm lint --strict "deploy/helm/$chart"
  helm template "$chart" "deploy/helm/$chart" \
    --namespace "tx-$chart" \
    >/dev/null
done

git diff --check
