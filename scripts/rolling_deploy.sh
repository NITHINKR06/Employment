#!/usr/bin/env bash
# Zero-downtime rolling deployment across ProMarket FastAPI instances (api-1, api-2, api-3).
# What it does:
#   Updates one instance at a time behind NGINX, waiting for /api/v1/health/ready
#   to return 200 OK before proceeding to the next instance. If any instance fails
#   readiness, automatically invokes scripts/rollback.sh to restore the previous tag.
# Connects to: docker-compose.ha.yml, scripts/rollback.sh

set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.ha.yml}"
NEW_TAG="${1:-latest}"
PREV_TAG="${2:-stable}"
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-30}"

wait_for_ready() {
  local service="$1"
  local elapsed=0
  while [ "$elapsed" -lt "$HEALTH_TIMEOUT" ]; do
    if docker compose -f "$COMPOSE_FILE" exec -T "$service" \
      python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready', timeout=2)" >/dev/null 2>&1; then
      echo "[rolling_deploy] ${service} is READY (${elapsed}s)"
      return 0
    fi
    sleep 2
    elapsed=$((elapsed + 2))
  done
  echo "[rolling_deploy] ERROR: ${service} failed readiness within ${HEALTH_TIMEOUT}s"
  return 1
}

echo "=== Starting rolling deploy (new=${NEW_TAG}, fallback=${PREV_TAG}) ==="
for svc in api-1 api-2 api-3; do
  echo "-> Updating ${svc} to tag ${NEW_TAG}..."
  IMAGE_TAG="$NEW_TAG" docker compose -f "$COMPOSE_FILE" up -d --no-deps "$svc"
  if ! wait_for_ready "$svc"; then
    echo "!!! Triggering automated rollback to ${PREV_TAG} !!!"
    "$(dirname "$0")/rollback.sh" "$PREV_TAG"
    exit 1
  fi
done

echo "=== Rolling deployment succeeded across all 3 instances ==="
