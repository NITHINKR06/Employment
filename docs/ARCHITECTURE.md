# ProMarket Distributed Architecture

ProMarket is built as a **horizontally scalable modular monolith** backed by a highly available PostgreSQL cluster, Redis caching, network resilience primitives, and full-stack observability.

## Request & Data Flow

```
Next.js / Locust
       │
       ▼
  NGINX (8080)  ── least_conn, bounded timeouts, safe GET retries
       │
       ├──► FastAPI 1 (X-Instance-Id: promarket-api-1)
       ├──► FastAPI 2 (X-Instance-Id: promarket-api-2)
       └──► FastAPI 3 (X-Instance-Id: promarket-api-3)
               │
               ├──► Redis 7 (6379)           ── fail-open search/profile cache
               ├──► External APIs            ── Firebase, Nominatim, SMS, WebPush
               │                                (timeouts, tenacity, circuit breakers)
               └──► HAProxy DB Router        ── :5000 RW primary, :5001 RO replicas
                       │
                       ▼
               PostgreSQL 16 HA Cluster (1 Primary + 2 Streaming Standbys)
                       ▲
                       └── Patroni + etcd (leader election & automatic failover)
```

## Key Subsystems

| Subsystem | Implementation | Purpose |
|---|---|---|
| Booking Concurrency | `backend/app/modules/bookings/service.py`, Alembic `0010` | Atomic `Booking` + `TimeSlot` transactions (`FOR UPDATE`), partial unique indexes, `Idempotency-Key` |
| Network Resilience | `backend/app/core/resilience.py`, `core/security.py`, `geocoding/`, `sms/`, `push/` | Async `CircuitBreaker`, bounded `tenacity` retries (reads only), `httpx` timeouts, Toxiproxy |
| Caching & Search | `backend/app/core/cache.py`, `professionals/service.py`, Alembic `0011` | Fail-open Redis read-through caching, composite indexes, `/api/v1/health/ready` |
| Horizontal Scaling | `docker/nginx/nginx.conf`, `docker-compose.ha.yml`, `tests/load/locustfile.py` | 3 FastAPI replicas behind NGINX + Locust 1-vs-3 instance benchmarks |
| Database HA | `docker/patroni/`, `docker/haproxy/haproxy.cfg`, `docker-compose.pg-ha.yml` | 1 primary + 2 standbys with Patroni/etcd failover and `scripts/test_failover.sh` |
| Observability | `backend/app/core/observability.py`, `docker-compose.observability.yml` | OpenTelemetry traces (Jaeger), Prometheus `/metrics`, Alertmanager, Grafana, runbooks |
| IaC & CI/CD | `infra/terraform/`, `.github/workflows/`, `scripts/rolling_deploy.sh` | Docker-provider Terraform modules, GitHub Actions CI, health-gated rolling deploy & rollback |
