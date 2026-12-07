"""SaaS tenancy: platform admins, plans, subscriptions and payments

Revision ID: c8a4f1d6e2b7
Revises: 9f1c3a7d2b45
Create Date: 2026-12-07 10:00:00.000000

Also replaces the per-tenant ``users`` email constraint with a global one:
one login email belongs to exactly one restaurant.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c8a4f1d6e2b7"
down_revision: str | None = "9f1c3a7d2b45"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- Platform operators (never tenant users) ---------------------------
    op.create_table(
        "platform_admins",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_platform_admins_email"),
    )

    # --- Plan catalog ------------------------------------------------------
    op.create_table(
        "subscription_plans",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("code", sa.String(length=8), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("price_npr", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "duration_days > 0", name="ck_subscription_plans_duration"
        ),
        sa.CheckConstraint("price_npr >= 0", name="ck_subscription_plans_price"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_subscription_plans_code"),
    )

    # --- Current term per restaurant --------------------------------------
    op.create_table(
        "saas_subscriptions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("restaurant_id", sa.UUID(), nullable=False),
        sa.Column("plan_id", sa.UUID(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "ACTIVE",
                "GRACE_PERIOD",
                "SUSPENDED",
                "EXPIRED",
                name="saas_subscription_status",
            ),
            server_default=sa.text("'ACTIVE'"),
            nullable=False,
        ),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("grace_ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "manual_cutoff",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("ends_at > starts_at", name="ck_saas_subscriptions_period"),
        sa.CheckConstraint(
            "grace_ends_at >= ends_at", name="ck_saas_subscriptions_grace"
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["subscription_plans.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["restaurant_id"], ["restaurants.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "restaurant_id", name="uq_saas_subscriptions_restaurant"
        ),
    )
    op.create_index(
        "ix_saas_subscriptions_status",
        "saas_subscriptions",
        ["status"],
        unique=False,
    )

    # --- SaaS payment ledger (separate from diner payments) ---------------
    op.create_table(
        "saas_payments",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("restaurant_id", sa.UUID(), nullable=False),
        sa.Column("subscription_id", sa.UUID(), nullable=True),
        sa.Column("plan_id", sa.UUID(), nullable=False),
        sa.Column("amount_npr", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column(
            "payment_method",
            sa.Enum(
                "BANK_TRANSFER",
                "ESEWA_QR",
                "KHALTI_QR",
                "CASH",
                name="saas_payment_method",
            ),
            nullable=False,
        ),
        sa.Column("reference_code", sa.String(length=120), nullable=False),
        sa.Column("proof_image_url", sa.String(length=500), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING", "APPROVED", "REJECTED", name="saas_payment_status"
            ),
            server_default=sa.text("'PENDING'"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.UUID(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("amount_npr >= 0", name="ck_saas_payments_amount"),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["subscription_plans.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["restaurant_id"], ["restaurants.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"], ["platform_admins.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["subscription_id"], ["saas_subscriptions.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_saas_payments_restaurant_created",
        "saas_payments",
        ["restaurant_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_saas_payments_status_created",
        "saas_payments",
        ["status", "created_at"],
        unique=False,
    )

    # --- One email = one restaurant ---------------------------------------
    op.execute("UPDATE users SET email = lower(btrim(email))")
    # Fail with a readable message rather than a bare unique violation if the
    # existing data has the same address at two outlets.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM users GROUP BY email HAVING count(*) > 1
            ) THEN
                RAISE EXCEPTION
                    'Cannot enforce one email per restaurant: duplicate users.email rows exist'
                    USING HINT = 'Reassign one outlet''s login email, then rerun the migration.';
            END IF;
        END $$;
        """
    )
    op.drop_constraint("uq_users_restaurant_email", "users", type_="unique")
    op.create_unique_constraint("uq_users_email", "users", ["email"])


def downgrade() -> None:
    op.drop_constraint("uq_users_email", "users", type_="unique")
    op.create_unique_constraint(
        "uq_users_restaurant_email", "users", ["restaurant_id", "email"]
    )

    op.drop_index("ix_saas_payments_status_created", table_name="saas_payments")
    op.drop_index(
        "ix_saas_payments_restaurant_created", table_name="saas_payments"
    )
    op.drop_table("saas_payments")
    op.drop_index(
        "ix_saas_subscriptions_status", table_name="saas_subscriptions"
    )
    op.drop_table("saas_subscriptions")
    op.drop_table("subscription_plans")
    op.drop_table("platform_admins")

    # drop_table does not remove PostgreSQL enum types.
    op.execute("DROP TYPE IF EXISTS saas_payment_status")
    op.execute("DROP TYPE IF EXISTS saas_payment_method")
    op.execute("DROP TYPE IF EXISTS saas_subscription_status")
