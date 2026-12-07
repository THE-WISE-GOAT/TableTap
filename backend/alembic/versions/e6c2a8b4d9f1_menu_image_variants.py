"""menu item image blur placeholder

Revision ID: e6c2a8b4d9f1
Revises: c8a4f1d6e2b7
Create Date: 2026-12-07 15:00:00.000000

``menu_items.image_url`` keeps pointing at the 960px WebP for old clients;
``image_blur_data_url`` stores the tiny inline placeholder. The 320/640 files
are derived from the same deterministic directory, so no extra columns are
needed for them.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e6c2a8b4d9f1"
down_revision: str | None = "c8a4f1d6e2b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "menu_items", sa.Column("image_blur_data_url", sa.Text(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("menu_items", "image_blur_data_url")
