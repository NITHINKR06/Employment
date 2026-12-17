"""Unit tests for OpenTelemetry, Prometheus /metrics, and structured JSON logging (#53)."""

import json
import logging

import pytest

from app.core.observability import BOOKING_CONFLICTS_TOTAL, JsonLogFormatter


@pytest.mark.asyncio
async def test_prometheus_metrics_endpoint_exposes_http_and_custom_metrics(client):
    """Verify /metrics returns Prometheus exposition format including custom ProMarket counters."""
    BOOKING_CONFLICTS_TOTAL.inc(0)
    await client.get("/api/v1/health")
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    body = resp.text
    assert "http_request_duration_seconds" in body
    assert "promarket_booking_conflicts_total" in body


def test_json_log_formatter_emits_valid_json_with_trace_fields():
    """Verify JsonLogFormatter outputs structured JSON with level, logger, message, trace_id."""
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="promarket.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    parsed = json.loads(formatter.format(record))
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "promarket.test"
    assert parsed["message"] == "hello world"
    assert "trace_id" in parsed
    assert "span_id" in parsed
