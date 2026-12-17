"""Network resilience primitives: timeouts, bounded retries, and circuit breakers.

What it does:
- Provides an async-compatible `AsyncCircuitBreaker` (CLOSED / OPEN / HALF_OPEN).
- Provides `retry_idempotent` using `tenacity` with exponential backoff + jitter.
- Provides `create_async_http_client` with explicit connect/read/write/pool timeouts.

How it works:
- `AsyncCircuitBreaker` tracks consecutive infrastructure failures under an
  `asyncio.Lock`. Once `failure_threshold` is reached, it trips to `OPEN` and
  fast-fails callers with `CircuitBreakerOpenError` (HTTP 503) for `recovery_timeout`
  seconds, after which a single `HALF_OPEN` probe is allowed through.
- `retry_idempotent` retries transient network/timeout errors up to `max_attempts`
  and must ONLY be used for idempotent reads (never booking/payment writes).

Connects to:
- `app/core/security.py` (Firebase Auth verification)
- `app/modules/geocoding/client.py` (Nominatim geocoding reads)
- `app/modules/sms/client.py` (SMS gateway notifications)
- `app/modules/push/client.py` (Web Push delivery)
"""

import asyncio
import enum
import time
from typing import Awaitable, Callable, TypeVar

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.core.errors import ServiceUnavailableError

T = TypeVar("T")


class CircuitState(str, enum.Enum):
    """States of the circuit breaker state machine."""

    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreakerOpenError(ServiceUnavailableError):
    """Raised when a circuit breaker is OPEN and rejects calls fast."""

    def __init__(self, breaker_name: str):
        super().__init__(f"Dependency '{breaker_name}' is temporarily unavailable (circuit open)")
        self.breaker_name = breaker_name


class AsyncCircuitBreaker:
    """Async-safe circuit breaker protecting external service calls."""

    def __init__(
        self,
        name: str,
        *,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
        ignored_exceptions: tuple[type[BaseException], ...] = (),
    ):
        self.name = name
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._clock = clock
        self._ignored_exceptions = ignored_exceptions
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at: float | None = None
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CircuitState:
        """Return current circuit state, reflecting elapsed recovery_timeout."""
        if (
            self._state == CircuitState.OPEN
            and self._opened_at is not None
            and (self._clock() - self._opened_at) >= self._recovery_timeout
        ):
            return CircuitState.HALF_OPEN
        return self._state

    def reset(self) -> None:
        """Reset breaker back to CLOSED (useful in tests and manual recovery)."""
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at = None

    async def call(self, fn: Callable[[], Awaitable[T]]) -> T:
        """Execute `fn()` guarded by the circuit breaker state machine."""
        async with self._lock:
            current = self.state
            if current == CircuitState.OPEN:
                raise CircuitBreakerOpenError(self.name)
            if current == CircuitState.HALF_OPEN:
                self._state = CircuitState.HALF_OPEN

        try:
            result = await fn()
        except BaseException as exc:
            # Business/validation errors (e.g. 401 invalid token, 410 gone) should
            # propagate without counting as dependency infrastructure failures.
            if self._ignored_exceptions and isinstance(exc, self._ignored_exceptions):
                raise
            async with self._lock:
                self._failure_count += 1
                if (
                    self._state == CircuitState.HALF_OPEN
                    or self._failure_count >= self._failure_threshold
                ):
                    self._state = CircuitState.OPEN
                    self._opened_at = self._clock()
            raise

        async with self._lock:
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._opened_at = None
        return result


async def retry_idempotent(
    fn: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 3,
    initial_wait: float = 0.1,
    max_wait: float = 1.5,
    retry_on: tuple[type[BaseException], ...] = (httpx.TimeoutException, httpx.TransportError),
) -> T:
    """Run an idempotent async call with bounded exponential backoff + jitter.

    NEVER use this for non-idempotent booking or payment write operations.
    """
    async for attempt in AsyncRetrying(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential_jitter(multiplier=initial_wait, max=max_wait),
        retry=retry_if_exception_type(retry_on),
        reraise=True,
    ):
        with attempt:
            return await fn()
    raise RuntimeError("Unreachable retry_idempotent exit")  # pragma: no cover


def create_async_http_client(
    *,
    timeout_seconds: float = 5.0,
    connect_timeout: float = 2.0,
) -> httpx.AsyncClient:
    """Create an httpx.AsyncClient with explicit connect/read/write/pool timeouts."""
    timeout = httpx.Timeout(
        timeout_seconds,
        connect=connect_timeout,
        read=timeout_seconds,
        write=timeout_seconds,
        pool=connect_timeout,
    )
    return httpx.AsyncClient(timeout=timeout)
