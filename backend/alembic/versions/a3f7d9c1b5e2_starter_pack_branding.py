"""starter-pack branding, receipt text and takeaway counter

Revision ID: a3f7d9c1b5e2
Revises: e6c2a8b4d9f1
Create Date: 2026-12-09 10:00:00.000000

Adds the columns a starter template needs (colours, receipt header/footer, logo
placeholder, template code) and marks the takeaway counter row so its QR opens
the takeaway menu instead of a dine-in session.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3f7d9c1b5e2"
down_revision: str | None = "e6c2a8b4d9f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "restaurants",
        sa.Column(
            "primary_color",
            sa.String(length=9),
            server_default=sa.text("'#c2410c'"),
            nullable=False,
        ),
    )
    op.add_column(
        "restaurants",
        sa.Column(
            "accent_color",
            sa.String(length=9),
            server_default=sa.text("'#0f766e'"),
            nullable=False,
        ),
    )
    op.add_column("restaurants", sa.Column("logo_url", sa.String(length=500)))
    op.add_column("restaurants", sa.Column("receipt_header", sa.String(length=160)))
    op.add_column("restaurants", sa.Column("receipt_footer", sa.String(length=240)))
    op.add_column("restaurants", sa.Column("starter_template", sa.String(length=32)))
    op.add_column(
        "restaurant_tables",
        sa.Column(
            "is_takeaway",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("restaurant_tables", "is_takeaway")
    op.drop_column("restaurants", "starter_template")
    op.drop_column("restaurants", "receipt_footer")
    op.drop_column("restaurants", "receipt_header")
    op.drop_column("restaurants", "logo_url")
    op.drop_column("restaurants", "accent_color")
    op.drop_column("restaurants", "primary_color")
