"""Unit tests verifying Indian seed data (employees and customer/employer accounts) (#69)."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import configure_mappers

import app.seed
from app.modules.professionals.models import Professional
from app.modules.users.models import Role, User
from app.seed import SEED_CUSTOMERS, SEED_PROFESSIONALS, seed_database


def test_seed_module_registers_all_sqlalchemy_mappers():
    """Ensure standalone `python -m app.seed` resolves all ORM relationships (e.g. Booking -> Review)."""
    assert app.seed is not None
    configure_mappers()


@pytest.mark.asyncio
async def test_seed_database_populates_indian_employees_and_customers_idempotently(db):
    """Verify seed_database inserts Indian professionals + customers and is idempotent."""
    count = await seed_database(db)
    assert count == len(SEED_PROFESSIONALS)

    # Re-running seed_database must not duplicate users or professionals
    second_count = await seed_database(db)
    assert second_count == len(SEED_PROFESSIONALS)

    pros = (await db.execute(select(Professional))).scalars().all()
    assert len(pros) == len(SEED_PROFESSIONALS)
    for pro in pros:
        # All coordinates fall within India's geographic bounding box (lat 6..38, lng 68..98)
        assert 6.0 <= float(pro.latitude) <= 38.0
        assert 68.0 <= float(pro.longitude) <= 98.0

    customers = (
        await db.execute(select(User).where(User.role == Role.USER))
    ).scalars().all()
    assert len(customers) == len(SEED_CUSTOMERS)
    for cust in customers:
        assert cust.phone is not None and cust.phone.startswith("+91")
