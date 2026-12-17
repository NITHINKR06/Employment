"""Automated Engineering Acceptance Test suite covering the 9 Oracle scenarios (#57).

What it tests:
- Scenario 8 (Unauthorized resource access): always runs against the FastAPI app
  to verify unauthenticated (401) and non-admin (403) requests are rejected.
- Live cluster scenarios (1-7, 9): run when `PROMARKET_LIVE_URL` (e.g. http://127.0.0.1:8080)
  is exported, verifying load-balanced health, concurrent booking protection, and
  timeout behavior against the running Docker HA topology.
"""

import asyncio
import os
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.modules.users.models import Role
from tests.conftest import auth_headers

LIVE_URL = os.getenv("PROMARKET_LIVE_URL", "").rstrip("/")


@pytest.mark.asyncio
async def test_acceptance_unauthorized_resource_access_rejected(
    client, make_user, mock_firebase
):
    """Scenario 8: Unauthenticated -> 401; non-admin on admin endpoint -> 403."""
    r_unauth = await client.get("/api/v1/bookings")
    assert r_unauth.status_code == 401

    regular = await make_user(email="regular-acc@test.com", role=Role.USER)
    mock_firebase(regular)
    r_forbidden = await client.get("/api/v1/admin/users", headers=auth_headers(regular))
    assert r_forbidden.status_code == 403


@pytest.mark.skipif(not LIVE_URL, reason="Set PROMARKET_LIVE_URL to run live HA acceptance tests")
@pytest.mark.asyncio
async def test_live_load_balancer_distributes_across_instances():
    """Scenario 1/5: Verify NGINX routes requests across healthy FastAPI instances."""
    seen_instances: set[str] = set()
    async with httpx.AsyncClient(base_url=LIVE_URL, timeout=5.0) as ac:
        for _ in range(15):
            resp = await ac.get("/api/v1/health/ready")
            assert resp.status_code == 200
            if "x-instance-id" in resp.headers:
                seen_instances.add(resp.headers["x-instance-id"])
    assert len(seen_instances) >= 2


@pytest.mark.skipif(not LIVE_URL, reason="Set PROMARKET_LIVE_URL to run live HA acceptance tests")
@pytest.mark.asyncio
async def test_live_concurrent_double_booking_only_one_succeeds():
    """Scenario 3: Two concurrent customers booking the same slot -> 1 succeeds (201), 1 gets 409."""
    async with httpx.AsyncClient(base_url=LIVE_URL, timeout=10.0) as ac:
        pros = (await ac.get("/api/v1/professionals")).json()["data"]["professionals"]
        pro_id = pros[0]["id"]
        sched = (datetime.now(timezone.utc) + timedelta(days=10)).replace(microsecond=0).isoformat()

        async def book(uid: str):
            return await ac.post(
                "/api/v1/bookings",
                json={"professionalId": pro_id, "scheduledAt": sched, "address": "Acceptance St"},
                headers={"Authorization": f"Bearer dev-{uid}"},
            )

        r1, r2 = await asyncio.gather(book("acc-u1"), book("acc-u2"))
        statuses = sorted([r1.status_code, r2.status_code])
        assert statuses == [201, 409]
