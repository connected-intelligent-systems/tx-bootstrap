#!/bin/bash
# Shared by up.sh, down.sh and bootstrap.sh. Expects LOCAL_DIR and ENV_FILE.
#
# TX_BOOTSTRAP_TUNNEL=1 runs the optional local operator tunnel (Headscale and
# an HTTP ingress) and publishes the consumer only through it. The provider
# keeps its direct endpoint, so the stack exercises both participant kinds.

TUNNEL_ENABLED="${TX_BOOTSTRAP_TUNNEL:-0}"
TUNNEL_HEADSCALE_URL="http://headscale.tunnel.test"
TUNNEL_DOMAIN="tunnel.test"
TUNNEL_CONSUMER_HOST="bpnl00000003azqp.tunnel.test"
TUNNEL_CONSUMER_AUTHKEY="$LOCAL_DIR/consumer/secrets/tailnet-authkey"

# Compose normalizes project names. Keep the guard and actual volume names
# in sync, and prevent an exported project name from overriding every role.
if [ -n "${COMPOSE_PROJECT_NAME:-}" ]; then
    echo "Unset COMPOSE_PROJECT_NAME for the local stack. Use COMPOSE_PROJECT_PREFIX instead." >&2
    exit 1
fi
if ! [[ "${COMPOSE_PROJECT_PREFIX:-tx-bootstrap-v06}" =~ ^[a-z0-9][a-z0-9_-]*$ ]]; then
    echo "Use a lowercase Compose project prefix starting with a letter or digit." >&2
    exit 1
fi

check_local_storage() {
    # Check before Compose can start PostgreSQL or change a previous installation.
    if [ -n "${TRACTUSX_EDC_TAG:-}" ]; then
        echo "Legacy EDC settings detected. Start with the 0.6 local.env.example and a fresh project." >&2
        exit 1
    fi
    local prefix="${COMPOSE_PROJECT_PREFIX:-tx-bootstrap-v06}" volumes layout volume postgres_volume
    postgres_volume="${prefix}-local-infrastructure_postgres-data"
    volumes="$(docker volume ls --quiet --filter "name=^$prefix-")"
    if grep -Fxq -- "$postgres_volume" <<<"$volumes"; then
        layout="$(docker volume inspect --format '{{if .Labels}}{{index .Labels "org.tractusx.tx-bootstrap.storage"}}{{end}}' "$postgres_volume")"
        if [ "$layout" != "0.6" ]; then
            echo "Refusing to reuse $postgres_volume. Choose a fresh 0.6 project prefix. See docs/local-deployment.md." >&2
            exit 1
        fi
    else
        # A previous reset might have removed only PostgreSQL, leaving old keys.
        while IFS= read -r volume; do
            case "$volume" in
                "$prefix"-operator_*|"$prefix"-provider_*|"$prefix"-consumer_*|"$prefix"-tunnel_*)
                    echo "Refusing to pair $volume with a new database. Choose a fresh 0.6 project prefix. See docs/local-deployment.md." >&2
                    exit 1
                    ;;
            esac
        done <<<"$volumes"
    fi
}

tunnel_enabled() {
    [ "$TUNNEL_ENABLED" = "1" ]
}

compose() {
    local domain="$1"
    shift
    local compose_file="$LOCAL_DIR/$domain/compose.yaml"
    local -a overrides=()

    case "$domain" in
        infrastructure)
            compose_file="$LOCAL_DIR/compose.yaml"
            ;;
        consumer)
            if tunnel_enabled; then
                compose_file="$LOCAL_DIR/consumer/tunnel.compose.yaml"
                # These keys also come from the sourced ENV_FILE, which would
                # otherwise take precedence over consumer/tunnel.env.
                overrides=(
                    "PARTICIPANT_PUBLIC_NETWORK=${COMPOSE_PROJECT_PREFIX:-tx-bootstrap-v06}-consumer-edge"
                    "PARTICIPANT_PUBLIC_NETWORK_EXTERNAL=false"
                    "PARTICIPANT_PORTAL_PREVIEW_ALLOWED_PRIVATE_HOSTS=provider-did,$TUNNEL_CONSUMER_HOST"
                    "TAILNET_AUTHKEY_FILE=$TUNNEL_CONSUMER_AUTHKEY"
                )
            fi
            ;;
    esac

    env ${overrides[@]+"${overrides[@]}"} \
        docker compose --env-file "$ENV_FILE" -f "$compose_file" "$@"
}

# compose_up <domain>: `up -d --remove-orphans`, restarting once each container
# whose health check last failed with HTTP 404. EDC-based runtimes (connectors,
# IdentityHub, BDRS) occasionally start without serving /api/check and answer
# readiness with 404 until they are restarted.
compose_up() {
    local domain="$1" service container output restarted=0
    compose "$domain" up -d --remove-orphans && return 0

    while read -r service container; do
        output="$(docker inspect --format '{{json .State.Health.Log}}' "$container" |
            jq -r 'last.Output // ""' || true)"
        case "$output" in
            *"HTTP/1.1 404"*|*"404 Not Found"*)
                echo "$service answers its readiness check with 404; restarting it once." >&2
                docker restart "$container" >/dev/null
                restarted=1
                ;;
        esac
    done < <(compose "$domain" ps --format '{{.Service}} {{.ID}} {{.Health}}' |
        awk '$3 == "unhealthy" { print $1, $2 }')

    [ "$restarted" = 1 ] || return 1
    compose "$domain" up -d --remove-orphans
}
