#!/usr/bin/env bash
# Automated rollback script for ProMarket FastAPI instances behind NGINX.
# Restores api-1, api-2, api-3 to the previous known-good image tag and verifies readiness.
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.ha.yml}"
ROLLBACK_TAG="${1:-stable}"

echo "=== Rolling back api-1, api-2, api-3 to tag: ${ROLLBACK_TAG} ==="
for svc in api-1 api-2 api-3; do
  IMAGE_TAG="$ROLLBACK_TAG" docker compose -f "$COMPOSE_FILE" up -d --no-deps "$svc"
  docker compose -f "$COMPOSE_FILE" exec -T "$svc" \
    python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready', timeout=5)"
  echo "[rollback] ${svc} restored and ready."
done

echo "=== Rollback complete ==="
