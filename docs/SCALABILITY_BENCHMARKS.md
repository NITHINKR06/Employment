# Horizontal Scaling & Search Benchmarks

ProMarket scales horizontally behind an **NGINX (`least_conn`)** load balancer distributing traffic across **3 stateless FastAPI replicas** (`promarket-api-1`, `promarket-api-2`, `promarket-api-3`), paired with **fail-open Redis read-through caching** and composite PostgreSQL search indexes (Alembic `0011`).

## How It Works

1. Clients hit `http://localhost:8080`. NGINX routes requests using `least_conn` and tags responses with `X-Instance-Id`.
2. Search and profile reads (`GET /api/v1/professionals`, `GET /api/v1/professionals/{id}`) check Redis first; on a miss they query PostgreSQL and populate Redis with bounded TTLs. If Redis is unavailable, requests fall back cleanly to PostgreSQL.
3. Booking writes (`POST /api/v1/bookings`) run inside an atomic PostgreSQL transaction with `SELECT ... FOR UPDATE` on `TimeSlot`, partial unique slot constraints, and `Idempotency-Key` deduplication.

## Observed 1-vs-3 Instance Locust Benchmark Results

**Test profile:** 60 concurrent users, spawn rate 15 users/s, 15s duration (`tests/load/locustfile.py`).

| Metric | 1 FastAPI Instance | 3 FastAPI Instances | Delta |
|---|---|---|---|
| **Total Requests** | 2,310 | 2,712 | +17.4% |
| **Throughput (req/s)** | 156.49 | 184.13 | +17.7% |
| **Overall Error Rate** | 0.17% (4 warmup 504s) | **0.00%** (0 fails) | Zero errors |
| **`POST /api/v1/bookings` Requests / Fails** | 227 / 0 (0.00%) | 267 / 0 (0.00%) | 0% booking errors |
| **`POST /api/v1/bookings` P50 / P95 / P99** | 6 ms / 47 ms / 2,000 ms | **4 ms / 26 ms / 40 ms** | **-98% P99 tail latency** |

## How to Reproduce Manually

### Step 1: Start the HA Stack
```bash
DEBUG=true just ha-up
```

### Step 2: Verify Load Balancing Across All 3 Instances
```bash
for i in {1..6}; do
  curl -sI http://localhost:8080/api/v1/health/ready | grep -i x-instance-id
done
```
Expected output shows `promarket-api-1`, `promarket-api-2`, and `promarket-api-3` rotating across requests.

### Step 3: Run the 1-vs-3 Locust Benchmark
```bash
# Default 30s per phase, or set LOCUST_DURATION=15s for a quick run
LOCUST_DURATION=15s ./scripts/run_benchmarks.sh
```
The script stops `api-2` and `api-3` for the 1-instance baseline, runs Locust via Docker (`locustio/locust:2.32.2`), restores all 3 instances via an `EXIT` trap, and runs the 3-instance benchmark.
