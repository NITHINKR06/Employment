# ProMarket Engineering Acceptance & Benchmark Report

## 9-Scenario Acceptance Matrix

| # | Scenario | Expected Result | Verification Artifact |
|---|---|---|---|
| 1 | One backend instance stops | Remaining instances continue serving | `docker/nginx/nginx.conf`, `scripts/run_acceptance_suite.sh` |
| 2 | External API unavailable | Bounded retries & circuit breaker activate | `backend/tests/unit/test_resilience.py`, `docker/toxiproxy/toxiproxy.json` |
| 3 | Two users book same slot | Only 1 valid booking succeeds (409 for loser) | `backend/tests/unit/test_booking_concurrency.py` |
| 4 | Database primary stops | Patroni promotes standby; HAProxy recovers | `scripts/test_failover.sh` |
| 5 | Traffic increases significantly | Measurable 1-vs-3 instance scaling | `tests/load/locustfile.py`, `scripts/run_benchmarks.sh` |
| 6 | Application update fails | Rolling deploy aborts & rolls back | `scripts/rolling_deploy.sh`, `scripts/rollback.sh` |
| 7 | API error rate increases | Prometheus/Alertmanager alert fires | `docker/prometheus/alerts.yml` |
| 8 | Unauthorized resource access | 401/403 rejected | `backend/tests/acceptance/test_engineering_acceptance.py` |
| 9 | Network latency increases | Requests respect configured timeouts | `backend/app/core/resilience.py`, `test_resilience.py` |

## Running Benchmarks & Failover Locally

```bash
# 1 vs 3 FastAPI instances benchmark
./scripts/run_benchmarks.sh

# Patroni primary kill -> RTO / RPO / lag measurement
./scripts/test_failover.sh

# Full acceptance suite
./scripts/run_acceptance_suite.sh
```

## Observed Local Benchmark & Failover Results

### Locust 1-vs-3 FastAPI Instance Benchmark (60 concurrent users, 15s)

| Metric | 1 FastAPI Instance | 3 FastAPI Instances |
|---|---|---|
| Total Requests | 2,310 | 2,712 |
| Throughput (req/s) | 156.49 | 184.13 |
| Overall Error Rate | 0.17% (4 warmup 504s) | 0.00% (0 fails) |
| `POST /api/v1/bookings` Requests / Fails | 227 / 0 (0.00%) | 267 / 0 (0.00%) |
| `POST /api/v1/bookings` P50 / P95 / P99 | 6 ms / 47 ms / 2,000 ms | 4 ms / 26 ms / 40 ms |

### Patroni 3-Node PostgreSQL Failover (`./scripts/test_failover.sh`)

- **Cluster topology:** `pg-node-1` (Leader) + `pg-node-2` & `pg-node-3` (`streaming`, 0 MB lag) behind HAProxy (`127.0.0.1:5000`) and `etcd`
- **Fault injected:** `docker kill promarket-pg-1`
- **New primary elected:** `promarket-pg-3`
- **RTO:** `29.5s`
- **RPO:** `0` lost out of `20` pre-failover committed probe rows (`Status: PASS`)
