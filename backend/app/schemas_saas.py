"""Response models shared by the Superadmin and restaurant subscription APIs.

They serialise ``Decimal`` money as strings, like the diner-facing schemas, so
no binary float ever touches an NPR amount between PostgreSQL and the browser.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.core.subscriptions import evaluate_state
from app.models import SaasPayment, SaasSubscription, SubscriptionPlan


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    duration_days: int
    price_npr: Decimal
    is_active: bool


class SubscriptionSummaryOut(BaseModel):
    plan_code: str | None
    plan_name: str | None
    status: str
    starts_at: datetime | None
    ends_at: datetime | None
    grace_ends_at: datetime | None
    manual_cutoff: bool


class SaasPaymentOut(BaseModel):
    id: uuid.UUID
    restaurant_id: uuid.UUID
    restaurant_name: str | None
    restaurant_slug: str | None
    subscription_id: uuid.UUID | None
    plan_id: uuid.UUID
    plan_code: str | None
    amount_npr: Decimal
    payment_method: str
    reference_code: str
    proof_image_url: str | None
    status: str
    notes: str | None
    reviewed_at: datetime | None
    created_at: datetime


def plan_out(plan: SubscriptionPlan) -> PlanOut:
    return PlanOut.model_validate(plan)


def subscription_summary(
    subscription: SaasSubscription | None,
) -> SubscriptionSummaryOut | None:
    if subscription is None:
        return None
    plan = subscription.plan
    return SubscriptionSummaryOut(
        plan_code=plan.code if plan else None,
        plan_name=plan.name if plan else None,
        status=evaluate_state(subscription).value,
        starts_at=subscription.starts_at,
        ends_at=subscription.ends_at,
        grace_ends_at=subscription.grace_ends_at,
        manual_cutoff=subscription.manual_cutoff,
    )


def payment_out(payment: SaasPayment) -> SaasPaymentOut:
    return SaasPaymentOut(
        id=payment.id,
        restaurant_id=payment.restaurant_id,
        restaurant_name=payment.restaurant.name if payment.restaurant else None,
        restaurant_slug=payment.restaurant.slug if payment.restaurant else None,
        subscription_id=payment.subscription_id,
        plan_id=payment.plan_id,
        plan_code=payment.plan.code if payment.plan else None,
        amount_npr=payment.amount_npr,
        payment_method=payment.payment_method.value,
        reference_code=payment.reference_code,
        proof_image_url=payment.proof_image_url,
        status=payment.status.value,
        notes=payment.notes,
        reviewed_at=payment.reviewed_at,
        created_at=payment.created_at,
    )
