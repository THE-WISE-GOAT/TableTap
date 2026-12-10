"""Profile pictures for staff and platform admins.

Revision ID: b7d3e9f2c4a1
Revises: a3f7d9c1b5e2
"""

from alembic import op
import sqlalchemy as sa

revision: str = "b7d3e9f2c4a1"
down_revision: str | None = "a3f7d9c1b5e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("avatar_url", sa.String(length=500), nullable=True))
    op.add_column(
        "platform_admins",
        sa.Column("avatar_url", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("platform_admins", "avatar_url")
    op.drop_column("users", "avatar_url")
