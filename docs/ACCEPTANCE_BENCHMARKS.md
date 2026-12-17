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
