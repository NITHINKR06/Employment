# ProMarket Distributed Architecture

ProMarket is a **horizontally scalable modular monolith** for local home services in India, backed by a 3-node Patroni PostgreSQL HA cluster, fail-open Redis caching, bounded network resilience primitives, and full-stack observability.

## System Architecture

```mermaid
flowchart TB
    Client["Next.js Frontend (:3000) / Locust Load"] -->|"HTTP :8080"| NGINX["NGINX Load Balancer (least_conn)"]

    subgraph App["Application Tier (Horizontal Scaling)"]
        NGINX --> API1["FastAPI Instance 1 (api-1)"]
        NGINX --> API2["FastAPI Instance 2 (api-2)"]
        NGINX --> API3["FastAPI Instance 3 (api-3)"]
    end

    subgraph Data["Caching & External Resilience"]
        API1 & API2 & API3 -->|"Fail-open cache"| Redis["Redis 7 (:6379)"]
        API1 & API2 & API3 -->|"HTTPX + Tenacity + Circuit Breaker"| Ext["Firebase / Nominatim / SMS / WebPush"]
        Ext -.->|"Fault Injection"| Toxi["Toxiproxy (:8474)"]
    end

    subgraph DB["PostgreSQL HA Cluster (Patroni + etcd)"]
        API1 & API2 & API3 -->|"RW :5000 / RO :5001"| HAProxy["HAProxy DB Router (:7000 stats & /metrics)"]
        HAProxy -->|"GET /primary -> 200"| PG1["pg-node-1"]
        HAProxy -->|"GET /replica -> 200"| PG2["pg-node-2"]
        HAProxy -->|"GET /replica -> 200"| PG3["pg-node-3"]
        PG1 <-->|"Streaming Replication"| PG2
        PG1 <-->|"Streaming Replication"| PG3
        PG1 & PG2 & PG3 <-->|"Leader Election"| Etcd["etcd (:2379)"]
    end

    subgraph Obs["Observability & Alerting"]
        Prom["Prometheus (:9090)"] -->|"Scrape /metrics"| API1 & API2 & API3 & HAProxy
        Prom --> Alert["Alertmanager (:9093)"]
        Prom --> Graf["Grafana (:3001)"]
        API1 & API2 & API3 -->|"OTLP :4318"| Jaeger["Jaeger (:16686)"]
    end
```

## Core Application Features

1. **Marketplace Discovery:** Search and filter Indian local professionals (plumbers, electricians, cleaners, painters, HVAC technicians, handymen) by trade, location, rate, and rating.
2. **Atomic Booking Engine:** `POST /api/v1/bookings` locks the `TimeSlot` (`SELECT ... FOR UPDATE`), enforces PostgreSQL partial unique indexes (`uq_bookings_active_slot`, `uq_bookings_idempotency_key`), and prevents double-booking across concurrent instances.
3. **UPI QR Payments & Reviews:** Customers pay via UPI QR, track booking lifecycle (`pending` → `confirmed` → `completed`), and submit verified reviews; professionals manage availability, earnings, and disputes.
4. **Network Resilience:** External calls (Firebase Auth, Nominatim geocoding, SMS, WebPush) use bounded `httpx` timeouts, `tenacity` retries (reads only), and async `CircuitBreaker`s tested under Toxiproxy fault injection.

## Key Subsystems & Detailed Results

| Subsystem | Implementation | Results & Run Guide |
|---|---|---|
| Booking Concurrency & Resilience | `backend/app/modules/bookings/service.py`, `backend/app/core/resilience.py`, Alembic `0010` | [Engineering Acceptance & Benchmarks](ACCEPTANCE_BENCHMARKS.md) |
| Horizontal Scaling & Search | `docker/nginx/nginx.conf`, `backend/app/core/cache.py`, Alembic `0011` | [Scalability Benchmarks](SCALABILITY_BENCHMARKS.md) |
| Database HA & Failover | `docker/patroni/patroni.yml`, `docker/haproxy/haproxy.cfg` | [Database HA & Failover](DATABASE_HA_FAILOVER.md) |
| Observability & Alerting | `backend/app/core/observability.py`, `docker/prometheus/`, `docker/grafana/` | [Observability & Alerting Results](OBSERVABILITY_RESULTS.md) |
| IaC & CI/CD | `infra/terraform/`, `.github/workflows/`, `scripts/rolling_deploy.sh` | [Infrastructure as Code](INFRASTRUCTURE.md) |
| Incident Runbooks | `docs/runbooks/db-primary-failover.md` | [DB Primary Failover Runbook](runbooks/db-primary-failover.md) |
