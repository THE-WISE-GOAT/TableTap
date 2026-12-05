"""add order idempotency key

Revision ID: 7b2e9c4d1a6f
Revises: 4f70c12f86df
Create Date: 2026-12-05 10:12:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7b2e9c4d1a6f"
down_revision: str | None = "4f70c12f86df"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
    )
    # NULLs are distinct in PostgreSQL, so existing and key-less orders do not
    # collide on this constraint.
    op.create_unique_constraint(
        "uq_orders_restaurant_idempotency",
        "orders",
        ["restaurant_id", "idempotency_key"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_orders_restaurant_idempotency", "orders", type_="unique"
    )
    op.drop_column("orders", "idempotency_key")
