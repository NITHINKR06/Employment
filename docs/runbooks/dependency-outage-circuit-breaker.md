# Runbook: External Dependency Outage / Circuit Breaker Open

## Symptoms
- `ProMarketCircuitBreakerOpen` alert fires in Alertmanager.
- Clients receive `503 Service Unavailable` on auth, or degraded `None`/`False` responses on geocoding/SMS.

## Diagnosis
1. Check `/metrics` for `promarket_circuit_breaker_state == 2` (OPEN).
2. Inspect structured JSON logs filtered by `level=WARNING` or `trace_id`.
3. Check if Toxiproxy or upstream network latency/timeouts are active.

## Mitigation
- Circuit breakers automatically probe (`HALF_OPEN`) after `recovery_timeout` (30s).
- Verify upstream health; once healthy, the next probe closes the circuit automatically.
- Never disable timeouts or add blind retries to booking/payment write endpoints.
