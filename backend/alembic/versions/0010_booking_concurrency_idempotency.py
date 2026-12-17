"""Add idempotency_key and active booking slot uniqueness constraint.

What it does:
- Adds `idempotency_key` column to `bookings` with a partial unique index per user.
- Adds a partial unique index `uq_bookings_active_pro_slot` on
  `(professional_id, scheduled_at)` for non-cancelled bookings.

How it works:
- Prevents concurrent FastAPI instances from double-booking the same professional
  at the same timestamp at the PostgreSQL index level, and prevents duplicate
  bookings when clients retry with the same `Idempotency-Key` header.

Connects to:
- `app/modules/bookings/models.py`
- `app/modules/bookings/service.py`
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("bookings", sa.Column("idempotency_key", sa.String(length=128), nullable=True))
    op.create_index(
        "uq_bookings_user_idempotency_key",
        "bookings",
        ["user_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index(
        "uq_bookings_active_pro_slot",
        "bookings",
        ["professional_id", "scheduled_at"],
        unique=True,
        postgresql_where=sa.text("status != 'CANCELLED' AND scheduled_at IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_bookings_active_pro_slot", table_name="bookings")
    op.drop_index("uq_bookings_user_idempotency_key", table_name="bookings")
    op.drop_column("bookings", "idempotency_key")
