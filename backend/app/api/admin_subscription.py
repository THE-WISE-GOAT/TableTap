"""Restaurant-side subscription screen.

An owner can always reach these two routes — even when the tenant is expired —
because this is where a renewal request is submitted and where the historical
ledger is read. Neither route mutates diner data.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import AuthContext, require_admin
from app.core.config import settings
from app.core.subscriptions import evaluate_state
from app.db import get_session
from app.models import (
    Restaurant,
    SaasPayment,
    SaasPaymentMethod,
    SaasPaymentStatus,
    SaasSubscription,
    SubscriptionPlan,
)
from app.schemas_saas import PlanOut, SaasPaymentOut, payment_out, plan_out
from app.services.images import (
    ALLOWED_IMAGE_TYPES,
    MAX_UPLOAD_BYTES,
    ImageError,
    compress_webp,
)

router = APIRouter(prefix="/api/admin/subscription", tags=["admin-subscription"])


class AdminSubscriptionStatusOut(BaseModel):
    restaurant_id: uuid.UUID
    restaurant_name: str
    plan: PlanOut | None
    status: str
    starts_at: datetime | None
    ends_at: datetime | None
    grace_ends_at: datetime | None
    manual_cutoff: bool
    available_plans: list[PlanOut]
    payments: list[SaasPaymentOut]


async def _save_proof(file: UploadFile, restaurant: Restaurant) -> str:
    """Store a compressed WebP under /media and return its public URL."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a JPEG, PNG or WebP image",
        )
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Images must be 5 MB or smaller",
        )
    try:
        compressed = await run_in_threadpool(compress_webp, data)
    except ImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    directory = Path(settings.media_root) / "subscription-proofs" / restaurant.slug
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_hex(12)}.webp"
    (directory / filename).write_bytes(compressed)
    return f"/media/subscription-proofs/{restaurant.slug}/{filename}"


@router.get("/status", response_model=AdminSubscriptionStatusOut)
async def get_subscription_status(
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminSubscriptionStatusOut:
    """Current term, computed state, upgrade options and renewal history."""
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )

    subscription = await session.scalar(
        select(SaasSubscription).where(
            SaasSubscription.restaurant_id == restaurant.id
        )
    )
    plans = (
        await session.scalars(
            select(SubscriptionPlan)
            .where(SubscriptionPlan.is_active.is_(True))
            .order_by(SubscriptionPlan.price_npr)
        )
    ).all()
    payments = (
        await session.scalars(
            select(SaasPayment)
            .where(SaasPayment.restaurant_id == restaurant.id)
            .order_by(SaasPayment.created_at.desc())
            .limit(50)
        )
    ).all()

    return AdminSubscriptionStatusOut(
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        plan=(
            plan_out(subscription.plan)
            if subscription is not None and subscription.plan
            else None
        ),
        status=evaluate_state(subscription).value,
        starts_at=subscription.starts_at if subscription is not None else None,
        ends_at=subscription.ends_at if subscription is not None else None,
        grace_ends_at=(
            subscription.grace_ends_at if subscription is not None else None
        ),
        manual_cutoff=(
            subscription.manual_cutoff if subscription is not None else False
        ),
        available_plans=[plan_out(plan) for plan in plans],
        payments=[payment_out(payment) for payment in payments],
    )


@router.post(
    "/renew",
    response_model=SaasPaymentOut,
    status_code=status.HTTP_201_CREATED,
)
async def request_renewal(
    plan_code: str = Form(min_length=1, max_length=8),
    payment_method: SaasPaymentMethod = Form(...),
    reference_code: str = Form(min_length=3, max_length=120),
    notes: str | None = Form(default=None, max_length=1000),
    proof: UploadFile | None = File(default=None),
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> SaasPaymentOut:
    """Submit a PENDING claim; a Superadmin reviews and approves it.

    The amount is the plan's price, never a client value, and the record is
    written to ``saas_payments`` — the diner ``payments`` table is untouched.
    """
    restaurant = await session.get(Restaurant, ctx.restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )

    plan = await session.scalar(
        select(SubscriptionPlan).where(
            SubscriptionPlan.code == plan_code.strip().upper(),
            SubscriptionPlan.is_active.is_(True),
        )
    )
    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown or inactive plan {plan_code!r}",
        )

    reference = reference_code.strip()
    if len(reference) < 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter the bank / wallet transaction reference",
        )

    proof_url = await _save_proof(proof, restaurant) if proof is not None else None
    subscription = await session.scalar(
        select(SaasSubscription).where(
            SaasSubscription.restaurant_id == restaurant.id
        )
    )

    payment = SaasPayment(
        restaurant_id=restaurant.id,
        subscription_id=subscription.id if subscription is not None else None,
        plan=plan,
        amount_npr=plan.price_npr,
        payment_method=payment_method,
        reference_code=reference,
        proof_image_url=proof_url,
        status=SaasPaymentStatus.PENDING,
        notes=(notes or "").strip() or None,
    )
    session.add(payment)
    await session.commit()

    stored = await session.scalar(
        select(SaasPayment).where(SaasPayment.id == payment.id)
    )
    if stored is None:  # pragma: no cover - commit just wrote it
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Payment request could not be read back",
        )
    return payment_out(stored)
