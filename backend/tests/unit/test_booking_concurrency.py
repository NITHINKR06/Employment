"""Concurrency and idempotency tests for booking creation (#48).

What it tests:
- Concurrent booking requests for the same TimeSlot allow only 1 winner (409 for loser).
- Concurrent/duplicate booking requests for the same (professional_id, scheduled_at)
  without slot_id are rejected by the partial unique index.
- Re-booking a cancelled scheduled_at slot is allowed.
- Idempotency-Key retries return the exact same booking without creating duplicates.
- Reusing an Idempotency-Key for a different professional raises 409 Conflict.
"""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from app.core.errors import ConflictError
from app.modules.availability.models import TimeSlot
from app.modules.bookings import service as booking_service
from app.modules.bookings.models import Booking, BookingStatus
from sqlalchemy import select
from app.modules.users.models import Role
from tests.conftest import (
    TestingSessionLocal,
    auth_headers,
)


@pytest.mark.asyncio
async def test_concurrent_slot_booking_allows_only_one_winner(
    tmp_path,
):
    """Simulate two customers racing for the exact same TimeSlot across separate DB sessions."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from app.core.db import Base
    from app.modules.professionals.models import Professional
    from app.modules.users.models import User

    db_file = tmp_path / "concurrent_test.db"
    local_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    LocalSession = async_sessionmaker(local_engine, class_=AsyncSession, expire_on_commit=False)

    async with local_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with LocalSession() as setup_db:
        pro_user = User(id="u-pro", firebase_uid="fb-pro", email="pro-race@test.com", name="Pro", role=Role.EMPLOYEE)
        cust1 = User(id="u-c1", firebase_uid="fb-c1", email="cust1@test.com", name="C1", role=Role.USER)
        cust2 = User(id="u-c2", firebase_uid="fb-c2", email="cust2@test.com", name="C2", role=Role.USER)
        setup_db.add_all([pro_user, cust1, cust2])
        await setup_db.flush()

        pro = Professional(id="pro-1", user_id=pro_user.id, title="Plumber", trade="Plumbing", hourly_rate=50.0)
        setup_db.add(pro)
        await setup_db.flush()

        starts_at = datetime.now(timezone.utc) + timedelta(days=2)
        slot = TimeSlot(
            id="slot-1",
            professional_id=pro.id,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=1),
        )
        setup_db.add(slot)
        await setup_db.commit()

    async def attempt(customer):
        async with LocalSession() as session:
            return await booking_service.create_booking(
                session,
                customer,
                {"professional_id": "pro-1", "slot_id": "slot-1", "address": "123 Main St"},
            )

    results = await asyncio.gather(
        attempt(cust1),
        attempt(cust2),
        return_exceptions=True,
    )

    successes = [r for r in results if isinstance(r, dict)]
    conflicts = [r for r in results if isinstance(r, ConflictError)]
    assert len(successes) == 1, f"Unexpected results: {results}"
    assert len(conflicts) == 1, f"Unexpected results: {results}"

    async with LocalSession() as verify_db:
        rows = (await verify_db.execute(select(Booking).where(Booking.professional_id == "pro-1"))).scalars().all()
        assert len(rows) == 1

    await local_engine.dispose()


@pytest.mark.asyncio
async def test_double_booking_same_scheduled_at_rejected_and_cancelled_rebookable(
    client, db, make_user, make_professional, mock_firebase
):
    """Verify partial unique index blocks active double-bookings but allows rebooking after cancel."""
    pro_user = await make_user(email="pro-sched@test.com", role=Role.EMPLOYEE)
    pro = await make_professional(user=pro_user)
    cust1 = await make_user(email="c1-sched@test.com")
    cust2 = await make_user(email="c2-sched@test.com")

    scheduled_at = (datetime.now(timezone.utc) + timedelta(days=3)).replace(microsecond=0).isoformat()
    cust1_headers = auth_headers(cust1)
    cust2_headers = auth_headers(cust2)
    pro_id = pro.id

    mock_firebase(cust1)
    r1 = await client.post(
        "/api/v1/bookings",
        json={"professionalId": pro_id, "scheduledAt": scheduled_at, "address": "Addr 1"},
        headers=cust1_headers,
    )
    assert r1.status_code == 201
    booking_id = r1.json()["data"]["booking"]["_id"]

    # Second customer requesting the exact same timestamp must get 409 Conflict
    mock_firebase(cust2)
    r2 = await client.post(
        "/api/v1/bookings",
        json={"professionalId": pro_id, "scheduledAt": scheduled_at, "address": "Addr 2"},
        headers=cust2_headers,
    )
    assert r2.status_code == 409

    # Cancel first booking, then second customer should succeed
    await db.refresh(cust1)
    mock_firebase(cust1)
    cancel_resp = await client.patch(
        f"/api/v1/bookings/{booking_id}",
        json={"status": "CANCELLED"},
        headers=cust1_headers,
    )
    assert cancel_resp.status_code == 200

    await db.refresh(cust2)
    mock_firebase(cust2)
    r3 = await client.post(
        "/api/v1/bookings",
        json={"professionalId": pro_id, "scheduledAt": scheduled_at, "address": "Addr 2"},
        headers=cust2_headers,
    )
    assert r3.status_code == 201


@pytest.mark.asyncio
async def test_idempotency_key_deduplicates_retries_and_rejects_mismatch(
    client, db, make_user, make_professional, mock_firebase
):
    """Same Idempotency-Key returns the same booking; different professional_id returns 409."""
    pro_user1 = await make_user(email="pro-idem1@test.com", role=Role.EMPLOYEE)
    pro1 = await make_professional(user=pro_user1)
    pro_user2 = await make_user(email="pro-idem2@test.com", role=Role.EMPLOYEE)
    pro2 = await make_professional(user=pro_user2)
    cust = await make_user(email="cust-idem@test.com")
    mock_firebase(cust)

    headers = {**auth_headers(cust), "Idempotency-Key": "req-abc-123"}
    r1 = await client.post(
        "/api/v1/bookings",
        json={"professionalId": pro1.id, "address": "Addr 1"},
        headers=headers,
    )
    assert r1.status_code == 201
    b1_id = r1.json()["data"]["booking"]["_id"]

    # Retry with exact same key & payload returns original booking without creating a new row
    r2 = await client.post(
        "/api/v1/bookings",
        json={"professionalId": pro1.id, "address": "Addr 1"},
        headers=headers,
    )
    assert r2.status_code == 201
    assert r2.json()["data"]["booking"]["_id"] == b1_id

    rows = (await db.execute(select(Booking).where(Booking.user_id == cust.id))).scalars().all()
    assert len(rows) == 1

    # Reusing key for a different professional must fail with 409
    r3 = await client.post(
        "/api/v1/bookings",
        json={"professionalId": pro2.id, "address": "Addr 2"},
        headers=headers,
    )
    assert r3.status_code == 409


def test_split_scheduled_at_formats_utc_timestamp_in_ist():
    """Verify UTC 08:30 formats as 2:00 PM IST in booking summaries (#78)."""
    utc_dt = datetime(2026, 12, 19, 8, 30, tzinfo=timezone.utc)
    split = booking_service._split_scheduled_at(utc_dt)
    assert split == {"date": "2026-12-19", "time": "2:00 PM"}


@pytest.mark.asyncio
async def test_concurrent_upsert_on_login_is_race_safe(tmp_path):
    """Concurrent first-signup upserts for the same firebase_uid must not raise IntegrityError (#78)."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from app.core.db import Base
    from app.modules.users import repository as user_repo
    from app.modules.users.models import Role, User

    db_file = tmp_path / "auth_race.db"
    local_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    LocalSession = async_sessionmaker(local_engine, class_=AsyncSession, expire_on_commit=False)

    async with local_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def call_upsert():
        async with LocalSession() as session:
            return await user_repo.upsert_on_login(
                session,
                firebase_uid="race-uid-1",
                email="race@promarket.in",
                name="Race User",
                role=Role.USER,
            )

    results = await asyncio.gather(call_upsert(), call_upsert())
    assert all(isinstance(u, User) for u in results)
    assert results[0].id == results[1].id

    await local_engine.dispose()
