# ProMarket

A full-stack local services marketplace for India — connect with verified professionals (plumbers, electricians, painters, HVAC technicians, cleaners, handymen) near you, book time slots atomically without double-booking, pay via UPI QR, and leave reviews.

Built as a **horizontally scalable, fault-tolerant, and observable modular monolith** designed to run end-to-end on `localhost`.

## What ProMarket Does

- **Customer Marketplace:** Search and filter professionals by trade, location, hourly rate, and rating; inspect portfolios, trust badges, and reviews; book slots with idempotency and double-booking protection; pay via UPI QR; and track disputes/notifications.
- **Professional Workspace:** Manage trade profile, skills, availability slots, incoming booking lifecycle (`pending` → `confirmed` → `completed`), earnings, and review responses.
- **Distributed Systems Reliability:** Horizontally scaled FastAPI replicas behind NGINX, fail-open Redis caching, atomic PostgreSQL slot locking, bounded retries + async circuit breakers for external APIs, 3-node Patroni PostgreSQL HA with automatic failover, and full Prometheus/Grafana/Jaeger observability.

## Architecture

```mermaid
flowchart LR
    Client["Next.js (:3000) / Clients"] -->|"HTTP :8080"| NGINX["NGINX LB (least_conn)"]
    NGINX --> API["3x FastAPI Replicas (api-1..3)"]
    API -->|"Read-through cache"| Redis["Redis 7 (:6379)"]
    API -->|"Timeouts + Retries + Circuit Breakers"| Ext["Firebase / Geocoding / SMS / Push"]
    API -->|"RW :5000 / RO :5001"| HAP["HAProxy (:7000)"]
    HAP --> PG["3-Node PostgreSQL 16 (Patroni + etcd)"]
    API & HAP -->|"/metrics"| Prom["Prometheus (:9090)"] --> Graf["Grafana (:3001) & Alertmanager (:9093)"]
    API -->|"OTLP :4318"| Jaeger["Jaeger (:16686)"]
```

See [Architecture Overview](docs/ARCHITECTURE.md) for the complete request and failover flow.

## Verified Engineering Capabilities

All 5 reliability and scaling phases have been verified live on `localhost`:

| Area | What Was Built & Verified | Detailed Report & Screenshots |
|---|---|---|
| **Booking Concurrency & Resilience** | Atomic `TimeSlot` row locking (`FOR UPDATE`), partial unique slot/idempotency indexes, `Idempotency-Key`, async circuit breakers, and Toxiproxy fault proxies (`130 passed, 2 skipped` tests; `0%` booking 500s under 60-user load) | [Engineering Acceptance & Benchmarks](docs/ACCEPTANCE_BENCHMARKS.md) |
| **Horizontal Scaling & Search** | NGINX `least_conn` across 3 FastAPI replicas + fail-open Redis caching + composite SQL indexes (`184.13 req/s`, `0.00%` errors, `40 ms` booking P99 vs `2,000 ms` on 1 instance) | [Scalability Benchmarks](docs/SCALABILITY_BENCHMARKS.md) |
| **Database HA & Failover** | 3-node PostgreSQL 16 cluster (`Patroni` + `etcd`) behind HAProxy (`RTO: 29.5s`, `RPO: 0` lost probe rows on primary kill) | [Database HA & Failover](docs/DATABASE_HA_FAILOVER.md) |
| **Observability & Alerting** | Prometheus (`5/5` targets UP, `4` SLO alert rules), Grafana live dashboard, Jaeger OTLP traces (`promarket-api`), and Alertmanager | [Observability & Alerting Results](docs/OBSERVABILITY_RESULTS.md) |
| **IaC & CI/CD** | Modular local Docker-provider Terraform (`infra/terraform/`), GitHub Actions CI, health-gated rolling deploy/rollback, and 9-scenario acceptance suite | [Infrastructure as Code](docs/INFRASTRUCTURE.md) |

## Tech Stack

| Layer | Tech |
|---|---|
| **Frontend** | Next.js 15, React 19, Tailwind CSS |
| **Backend** | Python 3.12+, FastAPI, Async SQLAlchemy, Alembic |
| **Database** | PostgreSQL 16 (Patroni + etcd 3-node HA, HAProxy RW/RO routing) |
| **Caching & LB** | Redis 7, NGINX (`least_conn` across 3 FastAPI replicas) |
| **Resilience** | HTTPX timeouts, Tenacity bounded retries, Async Circuit Breakers, Toxiproxy |
| **Observability** | OpenTelemetry, Prometheus, Grafana, Alertmanager, Jaeger |
| **Auth** | Firebase Authentication |
| **Infra & CI/CD** | Docker Compose, Terraform (`kreuzwerker/docker`), GitHub Actions, Locust |

## Quick Start

### 1. Single-Node App (Dev)
```bash
cp frontend/.env.example frontend/.env
cp backend/.env.example backend/.env
just up-d
```
- Frontend: [http://localhost:3000](http://localhost:3000)
- Backend API Docs: [http://localhost:8000/docs](http://localhost:8000/docs)

### 2. Full HA + Database HA + Observability Stack on `localhost`
```bash
DEBUG=true docker compose -f docker-compose.ha.yml up -d \
  && docker compose -f docker-compose.pg-ha.yml up -d \
  && docker compose -f docker-compose.observability.yml up -d
```
- **Load-Balanced API (NGINX → 3 FastAPI):** [http://localhost:8080/api/v1/health/ready](http://localhost:8080/api/v1/health/ready)
- **Grafana:** [http://localhost:3001](http://localhost:3001) (`admin` / `admin`)
- **Prometheus:** [http://localhost:9090/targets](http://localhost:9090/targets)
- **Jaeger Traces:** [http://localhost:16686](http://localhost:16686)
- **HAProxy Stats:** [http://localhost:7000](http://localhost:7000)
- **Alertmanager:** [http://localhost:9093](http://localhost:9093)

### 3. Without Docker
```bash
# Frontend
cd frontend && pnpm install && pnpm dev

# Backend
cd backend && uv sync --extra dev && uv run alembic upgrade head && uv run python -m app.seed && uv run uvicorn app.main:app --reload
```

## Useful Commands

| Command | Description |
|---|---|
| `just up` / `just up-d` | Build & start single-node dev stack |
| `just down` / `just nuke` | Stop containers (or wipe volumes with `nuke`) |
| `just ha-up` / `just ha-down` | Start / stop horizontally scaled HA stack |
| `just test-backend` | Run backend pytest suite inside container |
| `just migrate` | Apply Alembic migrations |
| `just benchmark` | Run Locust 1-vs-3 FastAPI instance benchmarks |
| `just failover-test` | Run controlled Patroni primary failover test (RTO/RPO) |
| `just acceptance` | Run the Engineering Acceptance Test suite |

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Scalability Benchmarks (1 vs 3 Instances)](docs/SCALABILITY_BENCHMARKS.md)
- [Database HA & Automatic Failover](docs/DATABASE_HA_FAILOVER.md)
- [Observability & Alerting Results](docs/OBSERVABILITY_RESULTS.md)
- [Engineering Acceptance & Benchmarks](docs/ACCEPTANCE_BENCHMARKS.md)
- [Infrastructure as Code (Terraform)](docs/INFRASTRUCTURE.md)
- [Incident Runbook: DB Primary Failover](docs/runbooks/db-primary-failover.md)
- [AI Agent Verification Rules](AGENTS.md)
