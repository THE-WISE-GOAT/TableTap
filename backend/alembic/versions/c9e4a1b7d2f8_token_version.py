"""Token version so a password change or reset ends old sessions.

Revision ID: c9e4a1b7d2f8
Revises: b7d3e9f2c4a1
"""

from alembic import op
import sqlalchemy as sa

revision: str = "c9e4a1b7d2f8"
down_revision: str | None = "b7d3e9f2c4a1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "token_version", sa.Integer(), nullable=False, server_default="0"
        ),
    )
    op.add_column(
        "platform_admins",
        sa.Column(
            "token_version", sa.Integer(), nullable=False, server_default="0"
        ),
    )


def downgrade() -> None:
    op.drop_column("platform_admins", "token_version")
    op.drop_column("users", "token_version")
