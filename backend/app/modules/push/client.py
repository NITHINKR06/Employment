"""Web Push client — VAPID-signed push, no paid push service.

Uses `pywebpush` lazily (imported inside `send`) so the dependency is only
required in environments that actually send push, not for import/tests.
"""

import asyncio
import json
import logging

from app.core.config import settings
from app.core.resilience import AsyncCircuitBreaker, CircuitBreakerOpenError
from app.modules.push.models import PushSubscription

logger = logging.getLogger(__name__)


class PushSubscriptionGone(Exception):
    """Raised when the push service reports the subscription no longer exists (HTTP 410)."""


# Circuit breaker for Web Push delivery; expired subscriptions (410) are ignored.
push_circuit_breaker = AsyncCircuitBreaker(
    "web-push",
    failure_threshold=5,
    recovery_timeout=30.0,
    ignored_exceptions=(PushSubscriptionGone,),
)


class WebPushClient:
    async def send(self, subscription: PushSubscription, *, title: str, message: str) -> None:
        """Deliver a push notification with thread offload, timeout, and circuit breaker."""
        from pywebpush import WebPushException, webpush  # lazy import

        async def _send_guarded() -> None:
            try:
                await asyncio.wait_for(
                    asyncio.to_thread(
                        webpush,
                        subscription_info={
                            "endpoint": subscription.endpoint,
                            "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
                        },
                        data=json.dumps({"title": title, "body": message}),
                        vapid_private_key=settings.vapid_private_key,
                        vapid_claims={"sub": settings.vapid_subject},
                    ),
                    timeout=5.0,
                )
            except WebPushException as exc:
                status_code = getattr(exc.response, "status_code", None)
                if status_code == 410:
                    raise PushSubscriptionGone() from exc
                raise

        try:
            await push_circuit_breaker.call(_send_guarded)
        except PushSubscriptionGone:
            raise
        except (CircuitBreakerOpenError, asyncio.TimeoutError, Exception) as exc:
            logger.warning("Push send to %s failed: %s", subscription.endpoint, exc)


_client: WebPushClient | None = None


def get_client() -> WebPushClient:
    global _client
    if _client is None:
        _client = WebPushClient()
    return _client
