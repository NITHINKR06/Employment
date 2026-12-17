"""Observability setup: OpenTelemetry tracing, Prometheus metrics, and structured JSON logs.

What it does:
- Configures structured JSON logging with `trace_id` and `span_id` correlation.
- Exposes `/metrics` using `prometheus_client` with HTTP request latency histograms,
  request counters, and custom ProMarket domain metrics (booking conflicts, cache
  hits/misses, circuit breaker state).
- Configures OpenTelemetry `TracerProvider` and instruments FastAPI + SQLAlchemy
  when `OTEL_EXPORTER_OTLP_ENDPOINT` is provided.

How it works:
- `setup_observability(app, engine)` registers a lightweight ASGI/HTTP metrics
  middleware and `/metrics` endpoint in `app/main.py`.
- `JsonLogFormatter` inspects `opentelemetry.trace.get_current_span()` so every log
  line emitted during a request carries the active `trace_id` and `span_id`.

Connects to:
- `app/main.py`
- `docker/prometheus/prometheus.yml` (scrapes `/metrics`)
- `docker/grafana/` (visualizes throughput, P50/P95/P99 latency, error rate)
"""

import json
import logging
import os
import time
from datetime import datetime, timezone

from fastapi import FastAPI, Request, Response
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from sqlalchemy.ext.asyncio import AsyncEngine

# ── Standard HTTP & Custom ProMarket Prometheus Metrics ──
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "handler", "status"],
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "handler"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
BOOKING_CONFLICTS_TOTAL = Counter(
    "promarket_booking_conflicts_total",
    "Total number of rejected concurrent or duplicate booking attempts",
)
CACHE_HITS_TOTAL = Counter(
    "promarket_cache_hits_total",
    "Total Redis cache hits",
    ["namespace"],
)
CACHE_MISSES_TOTAL = Counter(
    "promarket_cache_misses_total",
    "Total Redis cache misses",
    ["namespace"],
)
CIRCUIT_BREAKER_STATE = Gauge(
    "promarket_circuit_breaker_state",
    "Circuit breaker state (0=CLOSED, 1=HALF_OPEN, 2=OPEN)",
    ["dependency"],
)


class JsonLogFormatter(logging.Formatter):
    """Format log records as single-line JSON with OpenTelemetry trace correlation."""

    def format(self, record: logging.LogRecord) -> str:
        span = trace.get_current_span()
        ctx = span.get_span_context() if span else None
        trace_id = format(ctx.trace_id, "032x") if ctx and ctx.is_valid else None
        span_id = format(ctx.span_id, "016x") if ctx and ctx.is_valid else None

        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "instance_id": os.getenv("INSTANCE_ID", "promarket-api-1"),
            "trace_id": trace_id,
            "span_id": span_id,
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_structured_logging(level: int = logging.INFO) -> None:
    """Attach JsonLogFormatter to the root logger (idempotent)."""
    root = logging.getLogger()
    root.setLevel(level)
    if not any(isinstance(getattr(h, "formatter", None), JsonLogFormatter) for h in root.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        root.handlers = [handler]


def setup_observability(app: FastAPI, engine: AsyncEngine | None = None) -> None:
    """Wire Prometheus `/metrics`, OpenTelemetry tracing, and JSON logging into FastAPI."""
    configure_structured_logging()

    @app.middleware("http")
    async def prometheus_http_middleware(request: Request, call_next):
        if request.url.path == "/metrics":
            return await call_next(request)
        start = time.perf_counter()
        status_code = "500"
        try:
            response = await call_next(request)
            status_code = str(response.status_code)
            return response
        finally:
            duration = time.perf_counter() - start
            route = request.scope.get("route")
            handler = getattr(route, "path", request.url.path)
            HTTP_REQUESTS_TOTAL.labels(
                method=request.method, handler=handler, status=status_code
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=request.method, handler=handler
            ).observe(duration)

    @app.get("/metrics", include_in_schema=False)
    async def metrics_endpoint() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    # Configure OpenTelemetry tracing; only attach OTLP exporter when endpoint is set
    service_name = os.getenv("OTEL_SERVICE_NAME", "promarket-api")
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    if otlp_endpoint:
        provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{otlp_endpoint.rstrip('/')}/v1/traces"))
        )
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app, excluded_urls="/metrics,/api/v1/health")
    if engine is not None:
        SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)
