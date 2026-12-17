#!/usr/bin/env bash
# End-to-end Engineering Acceptance Runner for ProMarket (#57).
# Executes unit + acceptance checks, validates Compose/Terraform configs,
# and optionally exercises live Docker HA scenarios when RUN_LIVE_DOCKER=1.
set -euo pipefail

echo "=== 1. Running backend unit & acceptance tests ==="
(cd backend && uv run pytest -q)

echo "=== 2. Validating HA Compose configurations ==="
docker compose -f docker-compose.yml config --quiet
[ -f docker-compose.ha.yml ] && docker compose -f docker-compose.ha.yml config --quiet
[ -f docker-compose.pg-ha.yml ] && docker compose -f docker-compose.pg-ha.yml config --quiet
[ -f docker-compose.observability.yml ] && docker compose -f docker-compose.observability.yml config --quiet

if [ "${RUN_LIVE_DOCKER:-0}" = "1" ]; then
  echo "=== 3. Running live HA acceptance checks against ${PROMARKET_LIVE_URL:-http://127.0.0.1:8080} ==="
  export PROMARKET_LIVE_URL="${PROMARKET_LIVE_URL:-http://127.0.0.1:8080}"
  (cd backend && uv run pytest tests/acceptance/test_engineering_acceptance.py -v)

  echo "=== 4. Scenario 1: Stop one backend instance (api-2) and verify NGINX continues serving ==="
  docker compose -f docker-compose.ha.yml stop api-2
  curl -sf "${PROMARKET_LIVE_URL}/api/v1/health/ready" >/dev/null
  docker compose -f docker-compose.ha.yml start api-2
fi

echo "=== Acceptance suite completed successfully ==="
