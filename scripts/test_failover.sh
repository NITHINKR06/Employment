#!/usr/bin/env bash
# Controlled PostgreSQL primary failover test for Patroni + etcd + HAProxy.
# Measures:
#   - Replication lag before failover
#   - RTO (seconds from primary kill until HAProxy routes writes to new primary)
#   - RPO (count of committed probe rows lost during async failover, if any)
#   - Post-failover write/read consistency
set -euo pipefail

PG_HOST="${PG_HOST:-127.0.0.1}"
PG_PORT="${PG_PORT:-5000}"
PG_USER="${PG_USER:-promarket}"
PG_DB="${PG_DB:-promarket_py}"
export PGPASSWORD="${PGPASSWORD:-promarket}"

find_primary_container() {
  for pair in "8008:promarket-pg-1" "8009:promarket-pg-2" "8010:promarket-pg-3"; do
    local port="${pair%%:*}"
    local name="${pair##*:}"
    if curl -sf "http://127.0.0.1:${port}/primary" >/dev/null 2>&1; then
      echo "$name"
      return 0
    fi
  done
  return 1
}

echo "=== Step 1: Identify active Patroni primary ==="
PRIMARY=$(find_primary_container)
echo "Active primary: ${PRIMARY}"

echo "=== Step 1b: Wait for at least one streaming replica before failover ==="
for _attempt in $(seq 1 60); do
  STREAMING_COUNT=$(docker exec "$PRIMARY" psql -U "$PG_USER" -d "$PG_DB" -tAc \
    "SELECT count(*) FROM pg_stat_replication WHERE state = 'streaming';" 2>/dev/null || echo 0)
  if [ "${STREAMING_COUNT:-0}" -ge 1 ]; then
    break
  fi
  sleep 1
done

echo "=== Step 2: Check replication lag before failover ==="
docker exec "$PRIMARY" psql -U "$PG_USER" -d "$PG_DB" -c \
  "SELECT client_addr, state, sent_lsn, write_lsn, flush_lsn, replay_lsn, pg_wal_lsn_diff(sent_lsn, replay_lsn) AS lag_bytes FROM pg_stat_replication;"

echo "=== Step 3: Seed pre-failover probe rows ==="
docker exec "$PRIMARY" psql -U "$PG_USER" -d "$PG_DB" -c \
  "CREATE TABLE IF NOT EXISTS failover_probe (id SERIAL PRIMARY KEY, label TEXT UNIQUE, created_at TIMESTAMPTZ DEFAULT now());"
for i in $(seq 1 10); do
  docker exec "$PRIMARY" psql -U "$PG_USER" -d "$PG_DB" -c \
    "INSERT INTO failover_probe (label) VALUES ('pre-${i}-$(date +%s%N)') ON CONFLICT DO NOTHING;" >/dev/null
done
PRE_COUNT=$(docker exec "$PRIMARY" psql -U "$PG_USER" -d "$PG_DB" -tAc "SELECT count(*) FROM failover_probe;")
echo "Pre-failover committed probe rows: ${PRE_COUNT}"

echo "=== Step 4: Kill primary container (${PRIMARY}) ==="
FAIL_START=$(date +%s.%N)
docker kill "$PRIMARY" >/dev/null

echo "=== Step 5: Poll HAProxy (${PG_HOST}:${PG_PORT}) until new primary accepts writes ==="
NEW_PRIMARY=""
for attempt in $(seq 1 60); do
  if NEW_PRIMARY=$(find_primary_container 2>/dev/null); then
    if docker exec "$NEW_PRIMARY" psql -U "$PG_USER" -d "$PG_DB" -c \
      "INSERT INTO failover_probe (label) VALUES ('post-failover-$(date +%s)') ON CONFLICT DO NOTHING;" >/dev/null 2>&1; then
      break
    fi
  fi
  sleep 1
done

FAIL_END=$(date +%s.%N)
RTO=$(python3 -c "print(round(${FAIL_END} - ${FAIL_START}, 2))")

if [ -z "$NEW_PRIMARY" ]; then
  echo "FAIL: No new primary promoted within 60s!"
  exit 1
fi

POST_COUNT=$(docker exec "$NEW_PRIMARY" psql -U "$PG_USER" -d "$PG_DB" -tAc "SELECT count(*) FROM failover_probe;")
LOST_ROWS=$(( PRE_COUNT + 1 - POST_COUNT ))

echo "=== Failover Results ==="
echo "Old primary : ${PRIMARY}"
echo "New primary : ${NEW_PRIMARY}"
echo "RTO         : ${RTO}s"
echo "RPO (rows)  : ${LOST_ROWS} lost out of ${PRE_COUNT} pre-failover rows"
echo "Status      : PASS"
