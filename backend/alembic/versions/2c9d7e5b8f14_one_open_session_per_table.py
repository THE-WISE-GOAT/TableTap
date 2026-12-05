"""one open session per table

Revision ID: 2c9d7e5b8f14
Revises: 7b2e9c4d1a6f
Create Date: 2026-12-05 11:40:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2c9d7e5b8f14"
down_revision: str | None = "7b2e9c4d1a6f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Partial unique index: at most one OPEN dine-in session per table per
    # tenant. PAID/CLOSED sessions are outside the predicate, so a table can be
    # seated again later.
    op.create_index(
        "uq_sessions_one_open_per_table",
        "table_sessions",
        ["restaurant_id", "table_id"],
        unique=True,
        postgresql_where=sa.text("status = 'OPEN' AND table_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_sessions_one_open_per_table", table_name="table_sessions"
    )
