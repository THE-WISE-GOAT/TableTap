"""SaaS subscription rules: plans, periods and the computed state.

All of TableTap's own billing lives here and in the ``saas_*`` tables. It is
intentionally independent of ``bills``/``payments``, which are a restaurant's
diner revenue.

The *state* of a subscription is always derived from its dates plus the
Superadmin's ``manual_cutoff`` switch — never trusted from a stale ``status``
column. Callers persist the derived label when they change a term so an admin
screen and the database agree, but the guard re-derives it on every request.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import (
    SaasSubscription,
    SubscriptionPlan,
    SubscriptionStatus,
)


@dataclass(frozen=True, slots=True)
class PlanSpec:
    code: str
    name: str
    duration_days: int
    price_npr: Decimal


# Nepali B2B SaaS pricing. One month is the casual entry point; the longer
# terms discount the effective monthly rate (~11% off at 3M, ~17% at 6M, ~23%
# at 1Y) which is the usual shape of restaurant-software pricing in Kathmandu.
PLAN_CATALOG: tuple[PlanSpec, ...] = (
    PlanSpec("1M", "1 Month", 30, Decimal("1500.00")),
    PlanSpec("3M", "3 Months", 90, Decimal("4000.00")),
    PlanSpec("6M", "6 Months", 180, Decimal("7500.00")),
    PlanSpec("1Y", "1 Year", 365, Decimal("14000.00")),
)

PLAN_BY_CODE: dict[str, PlanSpec] = {spec.code: spec for spec in PLAN_CATALOG}


def evaluate_state(
    subscription: SaasSubscription | None, *, now: datetime | None = None
) -> SubscriptionStatus:
    """The authoritative state of a subscription right now.

    ``manual_cutoff`` beats every date. A stored ``SUSPENDED`` label is not
    consulted: clearing the switch must restore service immediately without a
    second write to a different column.
    """
    if subscription is None:
        return SubscriptionStatus.EXPIRED

    current = now or datetime.now(UTC)
    if subscription.manual_cutoff:
        return SubscriptionStatus.EXPIRED
    if current <= subscription.ends_at:
        return SubscriptionStatus.ACTIVE
    if current <= subscription.grace_ends_at:
        return SubscriptionStatus.GRACE_PERIOD
    return SubscriptionStatus.EXPIRED


def sync_status(
    subscription: SaasSubscription, *, now: datetime | None = None
) -> SubscriptionStatus:
    """Persist the derived label (``SUSPENDED`` when cut off on purpose)."""
    if subscription.manual_cutoff:
        subscription.status = SubscriptionStatus.SUSPENDED
    else:
        state = evaluate_state(subscription, now=now)
        # ``evaluate_state`` can only return ACTIVE/GRACE_PERIOD/EXPIRED here.
        subscription.status = state
    return subscription.status


def grace_period_end(ends_at: datetime) -> datetime:
    """A cut-off tenant keeps read access and settlement for this long."""
    return ends_at + timedelta(days=settings.saas_grace_days)


def new_period(
    *, duration_days: int, now: datetime | None = None
) -> tuple[datetime, datetime, datetime]:
    """``(starts_at, ends_at, grace_ends_at)`` for a fresh term."""
    starts = now or datetime.now(UTC)
    ends = starts + timedelta(days=duration_days)
    return starts, ends, grace_period_end(ends)


def extended_period(
    *,
    duration_days: int,
    current_starts_at: datetime | None,
    current_ends_at: datetime | None,
    now: datetime | None = None,
) -> tuple[datetime, datetime, datetime]:
    """Extend without losing time: a paid term is appended to the old one.

    When the old term already lapsed, the new one starts now instead of
    back-dating it.
    """
    current = now or datetime.now(UTC)
    if current_ends_at is not None and current_ends_at > current:
        starts = current_starts_at or current
        ends = current_ends_at + timedelta(days=duration_days)
    else:
        starts = current
        ends = current + timedelta(days=duration_days)
    return starts, ends, grace_period_end(ends)


async def ensure_plans(session: AsyncSession) -> dict[str, SubscriptionPlan]:
    """Upsert the catalog. Idempotent; shared by the seed and bootstrap CLI."""
    existing = {
        plan.code: plan
        for plan in (await session.scalars(select(SubscriptionPlan))).all()
    }
    for spec in PLAN_CATALOG:
        plan = existing.get(spec.code)
        if plan is None:
            plan = SubscriptionPlan(
                code=spec.code,
                name=spec.name,
                duration_days=spec.duration_days,
                price_npr=spec.price_npr,
                is_active=True,
            )
            session.add(plan)
            existing[spec.code] = plan
        else:
            plan.name = spec.name
            plan.duration_days = spec.duration_days
            plan.price_npr = spec.price_npr
    await session.flush()
    return existing
