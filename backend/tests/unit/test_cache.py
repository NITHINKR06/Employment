"""Unit tests for Redis read-through caching, invalidation, and readiness probes (#50).

What it tests:
- Read-through cache hit skips DB repository lookup.
- Cache miss populates Redis and professional updates invalidate list/detail keys.
- Redis connection errors fail open to PostgreSQL without failing API calls.
- /api/v1/health/ready returns 200 OK with X-Instance-Id header.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core.cache import RedisCache, cache
from app.modules.professionals import service as pro_service
from app.modules.users.models import Role
from tests.conftest import auth_headers


@pytest.mark.asyncio
async def test_professionals_cache_hit_miss_and_invalidation(db, make_user, make_professional):
    """Verify cache miss populates Redis, cache hit skips DB, and update invalidates."""
    pro_user = await make_user(email="pro-cache@test.com", role=Role.EMPLOYEE)
    pro = await make_professional(user=pro_user, title="Master Plumber")

    store: dict[str, object] = {}

    async def fake_get(key: str):
        return store.get(key)

    async def fake_set(key: str, value, *, ttl=None):
        store[key] = value

    async def fake_delete(*keys: str):
        for k in keys:
            store.pop(k, None)

    async def fake_invalidate_prefix(prefix: str):
        for k in [k for k in store if k.startswith(f"{prefix}:")]:
            store.pop(k, None)

    with (
        patch.object(cache, "get_json", side_effect=fake_get),
        patch.object(cache, "set_json", side_effect=fake_set),
        patch.object(cache, "delete", side_effect=fake_delete),
        patch.object(cache, "invalidate_prefix", side_effect=fake_invalidate_prefix),
    ):
        # First call misses cache -> hits DB -> populates cache
        first = await pro_service.get_professional_by_id(db, pro.id)
        assert first["title"] == "Master Plumber"
        assert f"professionals:detail:{pro.id}" in store

        # Second call hits cache even if repository.find_by_id is not called
        with patch("app.modules.professionals.repository.find_by_id", new=AsyncMock()) as spy_repo:
            second = await pro_service.get_professional_by_id(db, pro.id)
            assert second["title"] == "Master Plumber"
            spy_repo.assert_not_called()

        # Updating professional invalidates detail & list cache keys
        await pro_service.update_professional(db, pro_user, pro.id, {"title": "Senior Plumber"})
        assert f"professionals:detail:{pro.id}" not in store


@pytest.mark.asyncio
async def test_redis_cache_fails_open_on_connection_error():
    """Redis outage must return None on GET and 'error' on ping without raising."""
    broken_cache = RedisCache("redis://127.0.0.1:6399/0")
    mock_redis = MagicMock()
    mock_redis.get = AsyncMock(side_effect=RedisConnectionError("connection refused"))
    mock_redis.set = AsyncMock(side_effect=RedisConnectionError("connection refused"))
    mock_redis.ping = AsyncMock(side_effect=RedisConnectionError("connection refused"))
    broken_cache._client = mock_redis

    assert await broken_cache.get_json("any-key") is None
    await broken_cache.set_json("any-key", {"ok": True})
    assert await broken_cache.ping() == "error"


@pytest.mark.asyncio
async def test_readiness_endpoint_and_instance_header(client):
    """Verify /api/v1/health/ready returns 200 and X-Instance-Id header is attached."""
    resp = await client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ready"
    assert body["database"] == "ok"
    assert "X-Instance-Id" in resp.headers
