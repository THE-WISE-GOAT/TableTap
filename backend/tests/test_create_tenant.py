"""Tenant bootstrap: one login email belongs to exactly one restaurant.

The global email constraint is the identity guard; the slug remains the
duplicate-tenant guard. A bootstrap also provisions an active SaaS term.
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace

from sqlalchemy import func, select

import create_tenant
from app.db import SessionLocal
from app.models import Restaurant, User


def _slug() -> str:
    return f"tenant-{uuid.uuid4().hex[:10]}"


def _args(
    slug: str,
    email: str = "owner@example.com",
    password: str = "correct-horse-battery",
) -> SimpleNamespace:
    return SimpleNamespace(
        name=f"Cafe {slug}",
        slug=slug,
        admin_email=email,
        admin_password=password,
        admin_name="Owner",
        address=None,
        phone=None,
        vat="13",
        service_charge="0",
        plan_code="1M",
    )


async def test_the_same_email_cannot_own_two_restaurants() -> None:
    email = f"owner-{uuid.uuid4().hex[:8]}@example.com"

    assert await create_tenant.create(_args(_slug(), email)) == 0
    assert await create_tenant.create(_args(_slug(), email)) == 1

    async with SessionLocal() as session:
        owners = list(
            await session.scalars(
                select(User).where(func.lower(User.email) == email)
            )
        )
    assert len(owners) == 1
    assert owners[0].role.value == "ADMIN"
    assert owners[0].restaurant_id is not None


async def test_a_duplicate_slug_is_still_refused() -> None:
    slug = _slug()

    assert await create_tenant.create(_args(slug)) == 0
    assert await create_tenant.create(_args(slug)) == 1

    async with SessionLocal() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(Restaurant)
            .where(Restaurant.slug == slug)
        )
    assert count == 1
