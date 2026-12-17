# Runbook: High P95 Latency / DB Connection Exhaustion

## Symptoms
- `ProMarketHighP95Latency` alert (> 250ms) or `ProMarketHighErrorRate` (> 1%).

## Diagnosis
1. Check Grafana **P50 / P95 / P99 Request Latency** and **Healthy Backend Instances** panels.
2. Check Jaeger (`http://localhost:16686`) for slow SQLAlchemy or HTTPX spans.
3. Check Redis connectivity (`/api/v1/health/ready` -> `redis: ok` vs `error`).

## Mitigation
- If Redis is down, restore `promarket-ha-redis` so search/profile reads hit cache again.
- If a single FastAPI replica is saturated, scale replicas or restart the degraded container.
- Check PostgreSQL `pg_stat_activity` for long-running queries or lock contention.
