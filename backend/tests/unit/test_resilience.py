"""Unit tests for network resilience primitives and external client wrappers (#49).

What it tests:
- AsyncCircuitBreaker transitions: CLOSED -> OPEN -> HALF_OPEN -> CLOSED.
- ignored_exceptions do not trip the circuit breaker.
- retry_idempotent bounds attempts with exponential backoff.
- Firebase verification timeout/outage trips firebase_circuit_breaker and returns 503.
- Geocoding retries transient errors and degrades gracefully when circuit opens.
- SMS client does not blindly retry and degrades gracefully when circuit opens.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.core.errors import ServiceUnavailableError, UnauthorizedError
from app.core.resilience import (
    AsyncCircuitBreaker,
    CircuitBreakerOpenError,
    CircuitState,
    retry_idempotent,
)
from app.core.security import firebase_circuit_breaker, verify_firebase_token
from app.modules.geocoding.client import NominatimClient, geocoding_circuit_breaker
from app.modules.sms.client import SmsGatewayClient, sms_circuit_breaker


@pytest.mark.asyncio
async def test_circuit_breaker_lifecycle_and_ignored_exceptions():
    """Verify CLOSED -> OPEN -> HALF_OPEN -> CLOSED transitions and ignored_exceptions."""
    now = [0.0]
    breaker = AsyncCircuitBreaker(
        "test-svc",
        failure_threshold=2,
        recovery_timeout=10.0,
        clock=lambda: now[0],
        ignored_exceptions=(UnauthorizedError,),
    )
    assert breaker.state == CircuitState.CLOSED

    # Ignored exception must not increment failure count or open the breaker
    async def unauthorized():
        raise UnauthorizedError("bad token")

    with pytest.raises(UnauthorizedError):
        await breaker.call(unauthorized)
    with pytest.raises(UnauthorizedError):
        await breaker.call(unauthorized)
    assert breaker.state == CircuitState.CLOSED

    # Two infrastructure failures trip the breaker to OPEN
    async def boom():
        raise httpx.ConnectError("connection refused")

    for _ in range(2):
        with pytest.raises(httpx.ConnectError):
            await breaker.call(boom)
    assert breaker.state == CircuitState.OPEN

    # Subsequent calls fail fast without invoking fn
    called = False

    async def should_not_run():
        nonlocal called
        called = True
        return "ok"

    with pytest.raises(CircuitBreakerOpenError):
        await breaker.call(should_not_run)
    assert not called

    # Advance clock past recovery_timeout -> HALF_OPEN -> success closes breaker
    now[0] = 11.0
    assert breaker.state == CircuitState.HALF_OPEN

    async def healthy():
        return "ok"

    assert await breaker.call(healthy) == "ok"
    assert breaker.state == CircuitState.CLOSED


@pytest.mark.asyncio
async def test_retry_idempotent_bounds_attempts():
    """Verify retry_idempotent retries transient transport errors up to max_attempts."""
    attempts = 0

    async def flaky():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise httpx.ReadTimeout("slow upstream")
        return "recovered"

    result = await retry_idempotent(flaky, max_attempts=3, initial_wait=0.01, max_wait=0.02)
    assert result == "recovered"
    assert attempts == 3

    # Exhausting max_attempts re-raises the underlying exception
    attempts = 0

    async def always_down():
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectTimeout("down")

    with pytest.raises(httpx.ConnectTimeout):
        await retry_idempotent(always_down, max_attempts=2, initial_wait=0.01, max_wait=0.02)
    assert attempts == 2


@pytest.mark.asyncio
async def test_firebase_timeout_trips_circuit_breaker():
    """Verify blocking/slow Firebase verification times out and opens firebase_circuit_breaker."""
    firebase_circuit_breaker.reset()

    fake_req = MagicMock()
    fake_req.headers = {"authorization": "Bearer some-real-jwt"}

    async def slow_to_thread(*args, **kwargs):
        raise asyncio.TimeoutError()

    with (
        patch("app.core.security._get_firebase_app", return_value=MagicMock()),
        patch("app.core.security.asyncio.wait_for", side_effect=slow_to_thread),
    ):
        for _ in range(5):
            with pytest.raises(ServiceUnavailableError):
                await verify_firebase_token(fake_req)

        # 6th call fails fast with CircuitBreakerOpenError (503)
        with pytest.raises(CircuitBreakerOpenError):
            await verify_firebase_token(fake_req)

    firebase_circuit_breaker.reset()


@pytest.mark.asyncio
async def test_geocoding_and_sms_graceful_degradation_when_circuit_opens():
    """Verify NominatimClient and SmsGatewayClient degrade gracefully without raising."""
    geocoding_circuit_breaker.reset()
    sms_circuit_breaker.reset()

    geo = NominatimClient(min_interval=0.0)
    with patch.object(geo, "_fetch", side_effect=httpx.ConnectTimeout("timeout")):
        for _ in range(3):
            assert await geo.geocode("123 Main St") is None
        assert geocoding_circuit_breaker.state.value == "OPEN"
        # Open circuit immediately returns None
        assert await geo.geocode("123 Main St") is None

    sms = SmsGatewayClient(gateway_url="http://sms.local/send", api_key="k")
    with patch.object(sms, "_post", side_effect=httpx.ConnectError("refused")):
        for _ in range(3):
            assert await sms.send("+15550001111", "hi") is False
        assert sms_circuit_breaker.state.value == "OPEN"
        assert await sms.send("+15550001111", "hi") is False

    geocoding_circuit_breaker.reset()
    sms_circuit_breaker.reset()
