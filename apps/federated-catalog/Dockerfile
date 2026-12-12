# syntax=docker/dockerfile:1.7
FROM python:3.12-alpine3.25 AS python-base
RUN apk upgrade --no-cache

FROM python-base AS builder
WORKDIR /app
COPY apps/federated-catalog/pyproject.toml apps/federated-catalog/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-cache-dir uv==0.8.6 \
    && uv sync --frozen --no-dev --no-install-project
COPY apps/federated-catalog/src ./src
RUN uv sync --frozen --no-dev

FROM python-base AS runtime
# Only the build stage installs packages. Drop pip and its bundled wheel.
RUN python -m pip uninstall --yes pip \
    && rm -rf /usr/local/lib/python3.12/ensurepip \
    && addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH \
    FEDERATED_CATALOG_STORE_PATH=/data/oxigraph \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --from=builder --chown=app:app /app/src /app/src
RUN mkdir -p /data && chown app:app /data
COPY LICENSE NOTICE.md THIRD_PARTY_NOTICES.md /usr/share/doc/tx-bootstrap/
COPY licenses/ /usr/share/doc/tx-bootstrap/licenses/
USER app
EXPOSE 8000
CMD ["uvicorn", "federated_catalog.app:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
