"""freeze bill tax and service-charge rates

Revision ID: 9f1c3a7d2b45
Revises: 2c9d7e5b8f14
Create Date: 2026-12-05 16:05:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9f1c3a7d2b45"
down_revision: str | None = "2c9d7e5b8f14"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bills", sa.Column("vat_percent", sa.Numeric(precision=5, scale=2), nullable=True)
    )
    op.add_column(
        "bills",
        sa.Column(
            "service_charge_percent", sa.Numeric(precision=5, scale=2), nullable=True
        ),
    )
    # Existing bills were priced with their restaurant's current settings, so
    # that is the snapshot that keeps them unchanged from here on.
    op.execute(
        """
        UPDATE bills
        SET vat_percent = restaurants.vat_percent,
            service_charge_percent = restaurants.service_charge_percent
        FROM restaurants
        WHERE restaurants.id = bills.restaurant_id
        """
    )


def downgrade() -> None:
    op.drop_column("bills", "service_charge_percent")
    op.drop_column("bills", "vat_percent")
