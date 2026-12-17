# ProMarket Distributed Systems & Reliability Upgrade — Design Specification

**Date:** 2026-12-18  
**Target Architecture:** `temp/Untitled.svg` (local reference)  
**Repository:** `NITHINKR06/Employment`  
**Workflow:** GitHub Issues (`#47`–`#57`) -> Feature Branches -> Pull Requests -> Review -> Merge (no direct push to `main`)

---

## 1. Intent & Why

Upgrade ProMarket from a single-instance FastAPI + PostgreSQL app into a demonstrably scalable, fault-tolerant, highly available, and observable distributed backend system—running 100% locally via Docker and Docker-provider Terraform—to prove production systems engineering depth for Oracle interviews.

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- **Horizontal & Vertical Scaling:** NGINX load-balancing 3 FastAPI instances (`api-1`, `api-2`, `api-3`) with configurable CPU/memory limits, Redis read-through caching, composite SQL indexes, and Locust 1-vs-3 instance benchmarks.
- **Distributed Correctness:** Atomic booking transactions (`flush` + `SELECT ... FOR UPDATE`), partial unique DB constraint on active bookings `(professional_id, scheduled_at)`, and `Idempotency-Key` deduplication.
- **Network Resilience:** Unified `httpx` timeouts, `tenacity` bounded retries with exponential backoff (for idempotent reads only), async circuit breakers (`CLOSED`/`OPEN`/`HALF_OPEN`), and Toxiproxy fault injection.
- **Database High Availability:** 1 PostgreSQL 16 primary + 2 streaming standbys managed by Patroni + etcd, routed through HAProxy (`5000` RW primary, `5001` RO replicas), with automated RTO/RPO/lag failover verification.
- **Observability & Incident Management:** OpenTelemetry traces, Prometheus `/metrics`, Alertmanager rules, pre-provisioned Grafana dashboards, structured JSON logs with `trace_id`, and incident runbooks + RCA template.
- **Infrastructure & Change Management:** Local Docker-provider Terraform (`infra/terraform/`), GitHub Actions CI/CD (stacked CI + rolling-deploy/rollback PRs), and automated 9-scenario Engineering Acceptance Tests.

### Non-Goals
- Rewriting the modular monolith into microservices, Kubernetes, Kafka, or Rust.
- Provisioning paid cloud infrastructure (AWS/OCI/GCP) for local verification.

### Anti-Goals
- Blindly retrying non-idempotent booking/payment writes on failure.
- Assuming zero data loss on asynchronous PostgreSQL failover without measuring RPO.

---

## 3. Approaches Considered

1. **Phased Vertical-Slice Upgrade (Selected):** Keep ProMarket as a modular monolith and deliver 5 incremental phases across 11 scoped GitHub Issues (`#47`–`#57`) and separate feature branches (with CI/CD PRs stacked together). Keeps `main` green after every merge.
2. **Infra-First Big Bang:** Stand up all containers and Terraform in one giant PR before touching FastAPI code. Rejected due to high debugging friction and unreviewable PR size.
3. **Separate HA Harness:** Leave `docker-compose.yml` untouched and test synthetic endpoints. Rejected because real ProMarket booking/search flows must run on the HA stack.

---

## 4. Ticket & Branch Architecture

| Issue | Phase | Branch | Base | Scope |
|---|---|---|---|---|
| `#47` | Chore | `chore/oracle-upgrade-plan-and-gitignore` | `main` | Design spec, plan, `.gitignore` (`temp/`) |
| `#48` | Phase 1A | `feat/phase1-booking-concurrency-idempotency` | `main` | Atomic bookings, DB constraint, `Idempotency-Key` |
| `#49` | Phase 1B | `feat/phase1-network-resilience-toxiproxy` | `main` | `resilience.py`, async Firebase/external wrappers, Toxiproxy |
| `#50` | Phase 2A | `feat/phase2-redis-cache-and-query-opt` | `main` | Redis cache, SQL indexes, `/health/ready`, `X-Instance-Id` |
| `#51` | Phase 2B | `feat/phase2-nginx-scaling-locust` | `main` | NGINX LB, `docker-compose.ha.yml`, Locust benchmarks |
| `#52` | Phase 3 | `feat/phase3-postgres-ha-patroni-haproxy` | `main` | Patroni + etcd + HAProxy + `test_failover.sh` |
| `#53` | Phase 4 | `feat/phase4-observability-grafana-alerts` | `main` | OTel, Prometheus, Grafana, Alertmanager, runbooks |
| `#54` | Phase 5A (CI) | `ci/phase5-github-actions-ci` | `main` | GitHub Actions CI (pytest, alembic, docker, tf validate) |
| `#55` | Phase 5B (CD) | `ci/phase5-rolling-deploy-rollback` | `ci/phase5-github-actions-ci` | Stacked CD: rolling deploy + health-gated rollback |
| `#56` | Phase 5C | `feat/phase5-terraform-docker-iac` | `main` | Docker-provider Terraform modules + `INFRASTRUCTURE.md` |
| `#57` | Phase 5D | `feat/phase5-engineering-acceptance-tests` | `main` | 9-scenario acceptance test suite + benchmark docs |
