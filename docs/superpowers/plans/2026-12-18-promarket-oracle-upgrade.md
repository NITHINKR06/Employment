# ProMarket Distributed Systems & Reliability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade ProMarket into a horizontally scalable, fault-tolerant, highly available, and observable distributed backend system across 5 phases (`#47`–`#57`).

**Architecture:** Modular monolith FastAPI backend scaled to 3 instances behind NGINX, backed by Redis cache, HAProxy DB routing, and a 3-node PostgreSQL cluster (Patroni + etcd), instrumented with OpenTelemetry/Prometheus/Grafana/Alertmanager, fault-tested with Toxiproxy/Locust, and managed via Docker-provider Terraform and GitHub Actions CI/CD.

**Tech Stack:** Python 3.12+, FastAPI, Async SQLAlchemy, Alembic, PostgreSQL 16, Patroni, etcd, HAProxy, Redis 7, NGINX, Tenacity, HTTPX, OpenTelemetry, Prometheus, Grafana, Alertmanager, Toxiproxy, Locust, Terraform (`kreuzwerker/docker`), GitHub Actions.

**Spec:** [2026-12-18-promarket-oracle-upgrade-design.md](file:///home/nithinkr06/Documents/Employment/docs/superpowers/specs/2026-12-18-promarket-oracle-upgrade-design.md)

## Global Constraints
- No direct pushes to `main`; every ticket gets its own branch and PR.
- CI/CD PRs (`#54`, `#55`) are stacked together; all other PRs branch cleanly from `main`.
- Every new/edited code block includes clear comments explaining **what** it does, **how** it works, and **where** it connects.
- Never blindly retry non-idempotent booking/payment writes.
- All unit tests (`uv run pytest`) must remain green on SQLite in-memory and PostgreSQL.

## Review Focus
- Concurrent booking requests (`asyncio.gather`) hitting the same `professional_id` + `scheduled_at` or `slot_id` must allow at most 1 booking and return `409 Conflict` for losers.
- Retrying `POST /api/v1/bookings` with the same `Idempotency-Key` must return the original booking without creating duplicates; reusing a key with a different payload must return `422`/`409`.
- External dependency timeouts or outages must trip the circuit breaker and return graceful `503` without hanging the event loop.
- Redis unavailability must fail open to PostgreSQL rather than failing search/profile endpoints.
- Rolling deploy must abort and roll back if `/api/v1/health/ready` fails on any updated instance.

---

### Task 1 (`#47`): Repo Spec, Plan & `.gitignore`
- **Files:** `docs/superpowers/specs/2026-12-18-promarket-oracle-upgrade-design.md`, `docs/superpowers/plans/2026-12-18-promarket-oracle-upgrade.md`, `.gitignore`
- [x] Add `temp/` to `.gitignore`, commit spec + plan on `chore/oracle-upgrade-plan-and-gitignore`, push, and open PR.

### Task 2 (`#48`): Phase 1A — Atomic Booking Concurrency & `Idempotency-Key`
- **Files:** `backend/app/modules/bookings/models.py`, `backend/app/modules/bookings/repository.py`, `backend/app/modules/bookings/service.py`, `backend/app/modules/bookings/router.py`, `backend/app/modules/availability/service.py`, `backend/alembic/versions/0002_booking_concurrency_idempotency.py`, `backend/tests/unit/test_booking_concurrency.py`
- [ ] Write failing tests for concurrent double-booking rejection and `Idempotency-Key` deduplication.
- [ ] Add `idempotency_key` column + unique index and active-slot partial unique index via Alembic + ORM model.
- [ ] Refactor `create_booking` to flush inside a single transaction, lock slot (`FOR UPDATE` on Postgres), catch `IntegrityError` -> `ConflictError`, and handle `Idempotency-Key`.
- [ ] Verify with `uv run pytest`, commit, push, open PR.

### Task 3 (`#49`): Phase 1B — Network Resilience & Toxiproxy
- **Files:** `backend/pyproject.toml`, `backend/app/core/resilience.py`, `backend/app/core/security.py`, `backend/app/modules/geocoding/client.py`, `backend/app/modules/sms/service.py`, `backend/app/modules/push/service.py`, `docker/toxiproxy/toxiproxy.json`, `backend/tests/unit/test_resilience.py`
- [ ] Write failing tests for `CircuitBreaker` state transitions, bounded `tenacity` retries, and timeout enforcement.
- [ ] Implement `resilience.py` (`CircuitBreaker`, `with_retry`, shared `httpx.AsyncClient` timeouts) and wrap Firebase/geocoding/SMS/push.
- [ ] Add `docker/toxiproxy/toxiproxy.json` and verify tests pass.

### Task 4 (`#50`): Phase 2A — Redis Cache, SQL Indexes & Readiness Probe
- **Files:** `backend/pyproject.toml`, `backend/app/core/config.py`, `backend/app/core/cache.py`, `backend/app/modules/professionals/service.py`, `backend/app/main.py`, `backend/alembic/versions/0003_search_performance_indexes.py`, `backend/tests/unit/test_cache.py`
- [ ] Write failing tests for cache hit/miss/invalidation, Redis-down fail-open, and `/api/v1/health/ready`.
- [ ] Implement `cache.py`, integrate into `professionals/service.py`, add readiness probe & `X-Instance-Id` middleware, add Alembic indexes.
- [ ] Verify with `uv run pytest`, commit, push, open PR.

### Task 5 (`#51`): Phase 2B — NGINX Load Balancer & Locust Scaling Benchmarks
- **Files:** `docker/nginx/nginx.conf`, `docker-compose.ha.yml`, `tests/load/locustfile.py`, `scripts/run_benchmarks.sh`
- [ ] Configure NGINX upstream across `api-1`, `api-2`, `api-3` with `least_conn` and health checks.
- [ ] Create `docker-compose.ha.yml` and Locust load suite + benchmark comparison script (1 vs 3 instances).
- [ ] Validate `docker compose -f docker-compose.ha.yml config`, commit, push, open PR.

### Task 6 (`#52`): Phase 3 — PostgreSQL HA (Patroni + etcd + HAProxy) & Failover Test
- **Files:** `docker/patroni/Dockerfile`, `docker/patroni/patroni.yml`, `docker/haproxy/haproxy.cfg`, `scripts/test_failover.sh`
- [ ] Add Patroni + etcd 3-node PostgreSQL streaming replication config and HAProxy RW/RO routing.
- [ ] Add `scripts/test_failover.sh` measuring RTO, RPO, replication lag, and post-failover booking consistency.
- [ ] Validate configs, commit, push, open PR.

### Task 7 (`#53`): Phase 4 — OpenTelemetry, Prometheus, Grafana, Alertmanager & Runbooks
- **Files:** `backend/pyproject.toml`, `backend/app/core/observability.py`, `backend/app/main.py`, `docker/prometheus/prometheus.yml`, `docker/prometheus/alerts.yml`, `docker/alertmanager/alertmanager.yml`, `docker/grafana/provisioning/...`, `docs/runbooks/...`, `backend/tests/unit/test_observability.py`
- [ ] Instrument FastAPI/SQLAlchemy/HTTPX with OTel + Prometheus `/metrics` + structured JSON logs.
- [ ] Provision Prometheus, Alertmanager, Grafana dashboard, and incident runbooks + RCA template.
- [ ] Verify `/metrics` test passes, commit, push, open PR.

### Task 8 (`#54`): Phase 5A (CI #1) — GitHub Actions CI Pipeline
- **Files:** `.github/workflows/ci.yml`
- [ ] Add CI workflow running `pytest`, Alembic check, Docker build, and `terraform validate`.
- [ ] Commit, push `ci/phase5-github-actions-ci`, open PR targeting `main`.

### Task 9 (`#55`): Phase 5B (CD #2, stacked) — Rolling Deploy & Automated Rollback
- **Files:** `scripts/rolling_deploy.sh`, `scripts/rollback.sh`, `.github/workflows/cd-rolling-deploy.yml`
- [ ] Branch from `ci/phase5-github-actions-ci`, implement health-gated rolling update & rollback + CD workflow.
- [ ] Commit, push `ci/phase5-rolling-deploy-rollback`, open PR targeting `ci/phase5-github-actions-ci`.

### Task 10 (`#56`): Phase 5C — Docker-Provider Terraform IaC
- **Files:** `infra/terraform/main.tf`, `infra/terraform/variables.tf`, `infra/terraform/outputs.tf`, `infra/terraform/modules/*`, `docs/INFRASTRUCTURE.md`
- [ ] Implement modular `kreuzwerker/docker` Terraform configuration for the full HA stack + docs.
- [ ] Validate with `terraform fmt -check` / `terraform validate` (via Docker `hashicorp/terraform` if needed), commit, push, open PR.

### Task 11 (`#57`): Phase 5D — 9-Scenario Acceptance Suite & Benchmark Docs
- **Files:** `tests/acceptance/test_engineering_acceptance.py`, `scripts/run_acceptance_suite.sh`, `docs/ACCEPTANCE_BENCHMARKS.md`, `justfile`
- [ ] Implement automated acceptance suite covering all 9 Oracle scenarios + docs + `justfile` recipes.
- [ ] Run acceptance tests, commit, push, open PR.
