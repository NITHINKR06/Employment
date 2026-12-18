# ProMarket

A full-stack local services marketplace for India — connect with trusted professionals (plumbers, electricians, painters, HVAC technicians, cleaners, handymen) near you, book them atomically, pay via UPI QR, and leave reviews.

## What It Does

ProMarket bridges the gap between **customers** who need home/local services and **professionals** who offer them. Customers can search by trade, location, and availability, view portfolios and reviews, book a time slot with idempotency and double-booking protection, pay via UPI QR, and rate the work afterward. Professionals get a dashboard to manage their profile, services, bookings, and earnings.

## How It Works

```
Customer signs up (Firebase Auth)
  → Searches for a professional (cached in Redis, indexed in PostgreSQL)
  → Views their profile (bio, skills, portfolio, reviews, trust badges)
  → Books a service (atomic slot lock + Idempotency-Key deduplication)
  → Pays via UPI QR code
  → After the job, leaves a rating & review

Professional signs up
  → Creates a profile (trade, hourly rate, skills, portfolio images)
  → Receives & manages bookings (accept / complete / cancel)
  → Tracks payments & reviews on their dashboard
```

## Tech Stack

| Layer | Tech |
|-------|------|
| Frontend | Next.js 15, React 19, Tailwind CSS |
| Backend | Python 3.12+, FastAPI, Async SQLAlchemy, Alembic |
| Database | PostgreSQL 16 (Patroni + etcd 3-node HA, HAProxy RW/RO routing) |
| Caching & LB | Redis 7, NGINX (`least_conn` across 3 FastAPI replicas) |
| Resilience | HTTPX timeouts, Tenacity bounded retries, Async Circuit Breakers, Toxiproxy |
| Observability | OpenTelemetry, Prometheus, Grafana, Alertmanager, Jaeger |
| Auth | Firebase Authentication |
| Infra & CI/CD | Docker Compose, Terraform (`kreuzwerker/docker`), GitHub Actions, Locust |

## Quick Start

### With Docker (Single-Node Dev)

```bash
# Copy env files and fill in your values
cp frontend/.env.example frontend/.env
cp backend/.env.example backend/.env

# Start everything (Postgres + backend + frontend)
just up
```

Open [http://localhost:3000](http://localhost:3000) for the frontend and [http://localhost:8000/docs](http://localhost:8000/docs) for the API docs.

### Horizontally Scaled HA Stack (NGINX + 3 FastAPI + Redis + Toxiproxy)

```bash
just ha-up
```

Open [http://localhost:8080/api/v1/health/ready](http://localhost:8080/api/v1/health/ready) to inspect load-balanced readiness (`X-Instance-Id`).

### Without Docker

```bash
# Frontend (in one terminal)
cd frontend
pnpm install
pnpm dev

# Backend (in a separate terminal)
cd backend
uv sync --extra dev
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --reload
```

## Project Structure

```
.
├── .github/workflows/       # CI pipeline & rolling deploy/rollback CD workflows
├── backend/                 # FastAPI backend (app/, alembic/, tests/)
├── docker/                  # NGINX, HAProxy, Patroni, Prometheus, Grafana, Alertmanager, Toxiproxy
├── docs/                    # Architecture, infrastructure, benchmarks, and incident runbooks
├── frontend/                # Next.js frontend (src/, public/, prisma/)
├── infra/terraform/         # Modular local Docker-provider Terraform IaC
├── scripts/                 # Benchmarks, Patroni failover test, rolling deploy, acceptance suite
├── tests/load/              # Locust load-testing scenarios
├── AGENTS.md                # Mandatory pre-commit & pre-PR verification rules for all AI agents
├── docker-compose.yml       # Single-node dev stack
├── docker-compose.ha.yml    # NGINX + 3 FastAPI replicas + Redis + Postgres + Toxiproxy
├── docker-compose.pg-ha.yml # 3-node PostgreSQL (Patroni + etcd) + HAProxy
├── docker-compose.observability.yml # Prometheus + Alertmanager + Grafana + Jaeger
├── justfile                 # Task runner shortcuts
└── README.md
```

## Useful Commands

| Command | Description |
|---------|-------------|
| `just up` | Build & start single-node dev stack |
| `just down` | Stop all containers |
| `just nuke` | Stop & wipe all data volumes |
| `just ha-up` | Start horizontally scaled HA stack (NGINX + 3 FastAPI + Redis + Postgres + Toxiproxy) |
| `just ha-down` | Stop HA stack |
| `just test-backend` | Run backend pytest suite inside container |
| `just migrate` | Apply Alembic migrations |
| `just benchmark` | Run Locust 1-vs-3 FastAPI instance benchmarks |
| `just failover-test` | Run controlled Patroni primary failover test (RTO/RPO) |
| `just acceptance` | Run the 9-scenario Engineering Acceptance Test suite |

## Documentation

See the [`docs/`](docs/) directory for architecture, operations, and planning docs:

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Infrastructure as Code (Terraform)](docs/INFRASTRUCTURE.md)
- [Engineering Acceptance & Benchmarks](docs/ACCEPTANCE_BENCHMARKS.md)
- [Incident Runbooks & RCA Template](docs/runbooks/db-primary-failover.md)
- [AI Agent Verification Rules](AGENTS.md)
- [Backend Plan (FastAPI)](docs/BACKEND_PLAN.md)
- [Frontend Wiring Plan](docs/FRONTEND_WIRING_PLAN.md)
- [Roadmap](docs/ROADMAP.md)
