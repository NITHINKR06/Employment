#!/usr/bin/env bash
# Benchmark ProMarket with 1 FastAPI instance vs 3 FastAPI instances behind NGINX.
# Captures RPS, P50/P95/P99 latency, error rate, and container CPU/memory usage.
set -euo pipefail

RESULTS_DIR="${RESULTS_DIR:-/tmp/promarket-benchmarks}"
mkdir -p "$RESULTS_DIR"
USERS="${LOCUST_USERS:-60}"
SPAWN_RATE="${LOCUST_SPAWN_RATE:-15}"
DURATION="${LOCUST_DURATION:-30s}"

# Always restore api-2 and api-3 even if a single-instance benchmark exits non-zero
trap 'docker compose -f docker-compose.ha.yml start api-2 api-3 >/dev/null 2>&1 || true' EXIT

run_phase() {
  local label="$1"
  echo "=== Running Locust benchmark: ${label} (${USERS} users, ${DURATION}) ==="
  docker run --rm --network host \
    -v "$(pwd)/tests/load:/mnt/locust:ro" \
    -v "${RESULTS_DIR}:/results" \
    locustio/locust:2.32.2 \
    -f /mnt/locust/locustfile.py \
    --host http://127.0.0.1:8080 \
    --headless -u "$USERS" -r "$SPAWN_RATE" -t "$DURATION" \
    --csv="/results/${label}" \
    --only-summary || echo "[warn] Locust ${label} finished with non-zero exit (see error report above)"

  echo "--- Container resource usage (${label}) ---"
  docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" \
    promarket-nginx promarket-api-1 promarket-api-2 promarket-api-3 promarket-ha-redis promarket-ha-postgres \
    2>/dev/null || true
}

echo "1) Benchmarking 1 FastAPI instance (stopping api-2 and api-3)..."
docker compose -f docker-compose.ha.yml stop api-2 api-3
sleep 2
run_phase "1_instance"

echo "2) Restoring 3 FastAPI instances and benchmarking..."
docker compose -f docker-compose.ha.yml start api-2 api-3
sleep 6
run_phase "3_instances"

echo "=== Benchmark CSVs written to ${RESULTS_DIR} ==="
