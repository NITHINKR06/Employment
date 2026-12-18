# Observability & Alerting Results

ProMarket exposes **Prometheus metrics**, **OpenTelemetry distributed traces**, **Grafana dashboards**, and **Alertmanager SLO rules** across all backend instances and HAProxy.

## Verified Dashboards & Screenshots

### 1. Grafana — ProMarket Production Overview (`http://localhost:3001`)
- **Healthy Backend Instances:** `3`
- **Throughput:** `0.873 req/s`
- **P95 Latency:** `0.0347 s`
- **5xx Error Rate (%):** `0`
- **Charts:** P50 / P95 / P99 Request Latency and Booking Conflicts & Circuit Breaker State populated with live time-series data.

![Grafana — ProMarket Production Overview](images/grafana-overview.png)

### 2. Prometheus Targets (`http://localhost:9090/targets`)
All **5/5** configured scrape targets are `UP`:
- `promarket-api` (`3/3 UP`): `http://api-1:8000/metrics`, `http://api-2:8000/metrics`, `http://api-3:8000/metrics`
- `haproxy` (`1/1 UP`): `http://haproxy:7000/metrics`
- `prometheus` (`1/1 UP`): `http://localhost:9090/metrics`

![Prometheus Targets — 5/5 UP](images/prometheus-targets.png)

### 3. Prometheus SLO Alert Rules (`http://localhost:9090/alerts`)
All **4** SLO alert rules from `docker/prometheus/alerts.yml` (`promarket_slo_alerts`) are loaded and evaluated:
- `ProMarketHighErrorRate`
- `ProMarketHighP95Latency`
- `ProMarketBackendInstanceDown`
- `ProMarketCircuitBreakerOpen`

![Prometheus Alerts — 4 SLO Rules Loaded](images/prometheus-alerts.png)

### 4. Jaeger Distributed Tracing (`http://localhost:16686`)
`promarket-api` exports OTLP spans (`OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318`) covering FastAPI endpoints (`GET /api/v1/professionals`) and async SQLAlchemy queries (`SELECT`, `connect`).

![Jaeger — promarket-api Traces](images/jaeger-traces.png)

### 5. Alertmanager (`http://localhost:9093`)
Alertmanager is healthy and connected to Prometheus for routing firing SLO alerts.

![Alertmanager](images/alertmanager.png)

---

## How to Reproduce Manually

### Step 1: Start HA & Observability Stacks
```bash
DEBUG=true docker compose -f docker-compose.ha.yml up -d
docker compose -f docker-compose.pg-ha.yml up -d
docker compose -f docker-compose.observability.yml up -d
```

### Step 2: Generate Live Traffic & Traces
```bash
for i in $(seq 1 30); do
  curl -s -o /dev/null http://127.0.0.1:8080/api/v1/health/ready
  curl -s -o /dev/null http://127.0.0.1:8080/api/v1/professionals
done
```

### Step 3: Open & Verify UIs on `localhost`
1. **Grafana:** Open [http://localhost:3001](http://localhost:3001) (login: `admin` / `admin`) → **Dashboards → ProMarket → ProMarket Production Overview**.
2. **Prometheus:** Open [http://localhost:9090/targets](http://localhost:9090/targets) and [http://localhost:9090/alerts](http://localhost:9090/alerts).
3. **Jaeger:** Open [http://localhost:16686](http://localhost:16686) → select **`promarket-api`** → click **Find Traces**.
4. **Alertmanager:** Open [http://localhost:9093](http://localhost:9093).
