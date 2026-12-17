"""Async Redis cache client with fail-open degradation.

What it does:
- Provides `RedisCache` for JSON read-through caching, TTL management, and
  prefix-based cache invalidation.

How it works:
- Lazily initializes a `redis.asyncio.Redis` connection pool from `settings.redis_url`.
- Uses short connect/socket timeouts (1.0s) and catches `RedisError` / `OSError`
  so a Redis outage degrades gracefully to PostgreSQL without failing API requests.

Connects to:
- `app/core/config.py` (`settings.redis_url`, `settings.cache_ttl_seconds`)
- `app/modules/professionals/service.py` (search/profile caching & invalidation)
- `app/main.py` (`/api/v1/health/ready` readiness probe)
"""

import hashlib
import json
import logging
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisCache:
    """Thin async Redis JSON cache wrapper that fails open when Redis is unavailable."""

    def __init__(self, redis_url: str | None = None):
        self._redis_url = redis_url if redis_url is not None else settings.redis_url
        self._client: Redis | None = None

    def _get_client(self) -> Redis | None:
        if not self._redis_url:
            return None
        if self._client is None:
            self._client = Redis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
                health_check_interval=30,
            )
        return self._client

    @staticmethod
    def build_key(prefix: str, params: dict[str, Any]) -> str:
        """Build a deterministic, fixed-length cache key from query parameters."""
        canonical = json.dumps(params, sort_keys=True, default=str)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
        return f"{prefix}:{digest}"

    async def get_json(self, key: str) -> Any | None:
        """Fetch and decode JSON from Redis; return None on miss or Redis error."""
        client = self._get_client()
        if client is None:
            return None
        try:
            raw = await client.get(key)
            return json.loads(raw) if raw is not None else None
        except (RedisError, OSError, ValueError) as exc:
            logger.warning("Redis GET failed for key %s (failing open): %s", key, exc)
            return None

    async def set_json(self, key: str, value: Any, *, ttl: int | None = None) -> None:
        """Serialize `value` to JSON in Redis with TTL; ignore Redis errors."""
        client = self._get_client()
        if client is None:
            return
        try:
            payload = json.dumps(value, default=str)
            await client.set(key, payload, ex=ttl or settings.cache_ttl_seconds)
        except (RedisError, OSError, TypeError) as exc:
            logger.warning("Redis SET failed for key %s: %s", key, exc)

    async def delete(self, *keys: str) -> None:
        """Delete one or more exact cache keys."""
        client = self._get_client()
        if client is None or not keys:
            return
        try:
            await client.delete(*keys)
        except (RedisError, OSError) as exc:
            logger.warning("Redis DELETE failed for keys %s: %s", keys, exc)

    async def invalidate_prefix(self, prefix: str) -> None:
        """Scan and delete all keys matching `<prefix>:*` without blocking Redis."""
        client = self._get_client()
        if client is None:
            return
        try:
            keys = [k async for k in client.scan_iter(match=f"{prefix}:*", count=100)]
            if keys:
                await client.delete(*keys)
        except (RedisError, OSError) as exc:
            logger.warning("Redis prefix invalidation failed for %s: %s", prefix, exc)

    async def ping(self) -> str:
        """Return 'unconfigured', 'ok', or 'error' for the readiness health check."""
        client = self._get_client()
        if client is None:
            return "unconfigured"
        try:
            await client.ping()
            return "ok"
        except (RedisError, OSError):
            return "error"

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


cache = RedisCache()
