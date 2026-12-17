"""Add composite indexes for marketplace search and booking slot queries.

What it does:
- Adds composite index `ix_professionals_trade_rating_rate` on
  `professionals(trade, rating_avg, hourly_rate)` for filtered search/sort.
- Adds composite index `ix_bookings_pro_sched_status` on
  `bookings(professional_id, scheduled_at, status)` for slot availability lookups.

Connects to:
- `app/modules/professionals/repository.py`
- `app/modules/bookings/repository.py`
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_professionals_trade_rating_rate",
        "professionals",
        ["trade", "rating_avg", "hourly_rate"],
    )
    op.create_index(
        "ix_bookings_pro_sched_status",
        "bookings",
        ["professional_id", "scheduled_at", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_bookings_pro_sched_status", table_name="bookings")
    op.drop_index("ix_professionals_trade_rating_rate", table_name="professionals")
