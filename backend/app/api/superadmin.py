"""Platform Superadmin API: tenants, subscriptions and the SaaS ledger.

This surface is not tenant-scoped. Every route requires a ``scope=superadmin``
token from ``platform_admins``; tenant ADMIN/STAFF tokens are rejected with
403, and a superadmin token is rejected by every tenant guard in turn.

SaaS money never touches a diner's ``bills`` or ``payments``: approvals write
``saas_payments`` and extend ``saas_subscriptions`` only.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.api.deps import SuperadminContext, require_superadmin
from app.api.upload_utils import save_avatar
from app.core.security import (
    create_access_token,
    create_superadmin_token,
    hash_password,
    verify_password,
)
from app.core.starter_templates import DEFAULT_VAT, STARTER_TEMPLATES, get_template
from app.core.subscriptions import extended_period, new_period, sync_status
from app.db import get_session
from app.models import (
    PlatformAdmin,
    Restaurant,
    SaasPayment,
    SaasPaymentStatus,
    SaasSubscription,
    SubscriptionPlan,
    User,
    UserRole,
)
from app.schemas import RestaurantOut
from app.schemas_saas import (
    PlanOut,
    SaasPaymentOut,
    SubscriptionSummaryOut,
    payment_out,
    plan_out,
    subscription_summary,
)

from app.services.provisioning import provision_starter_pack

router = APIRouter(prefix="/api/superadmin", tags=["superadmin"])

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
# The only tenant a superadmin may impersonate. Real customers are never
# reachable through the demo button.
DEMO_SLUG = "superrestro"


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class SuperadminOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    avatar_url: str | None = None


class SuperadminLoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=1, max_length=128)


class SuperadminLoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    admin: SuperadminOut


class SuperadminProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=120)

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Enter a display name")
        return name


class SuperadminPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class TenantAdminPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_password: str = Field(min_length=8, max_length=128)


class AdminPasswordResetOut(BaseModel):
    message: str
    admin_email: str


class TenantAdminOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    is_active: bool


class SuperadminRestaurantOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    address: str | None
    phone: str | None
    vat_percent: Decimal
    service_charge_percent: Decimal
    primary_color: str
    accent_color: str
    logo_url: str | None
    starter_template: str | None
    is_active: bool
    created_at: datetime
    admin: TenantAdminOut | None
    subscription: SubscriptionSummaryOut | None


class NewTenantAdminIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=128)


class RestaurantCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=2, max_length=80, pattern=SLUG_PATTERN)
    address: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=24)
    # Optional overrides. When omitted, the starter template's defaults win;
    # without a template the column defaults (13% VAT, 0% service) apply.
    vat_percent: Decimal | None = Field(
        default=None, ge=0, le=100, max_digits=5, decimal_places=2
    )
    service_charge_percent: Decimal | None = Field(
        default=None, ge=0, le=100, max_digits=5, decimal_places=2
    )
    plan_code: str = Field(default="1M", min_length=1, max_length=8)
    template_code: str | None = Field(default=None, max_length=32)
    admin: NewTenantAdminIn


class RestaurantStatusIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manual_cutoff: bool | None = None
    # Deactivating hides the tenant from customers and staff (404 on public
    # routes); it is separate from a subscription cutoff, which is temporary.
    is_active: bool | None = None
    admin_password: str | None = Field(default=None, min_length=8, max_length=128)

    @model_validator(mode="after")
    def _needs_a_change(self) -> "RestaurantStatusIn":
        if (
            self.manual_cutoff is None
            and self.is_active is None
            and self.admin_password is None
        ):
            raise ValueError(
                "Provide manual_cutoff, is_active and/or admin_password"
            )
        return self


class SuperadminSubscriptionOut(BaseModel):
    id: uuid.UUID
    restaurant_id: uuid.UUID
    restaurant_name: str
    restaurant_slug: str
    plan: PlanOut | None
    summary: SubscriptionSummaryOut


class AssignSubscriptionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: str = Field(min_length=1, max_length=8)
    starts_at: datetime | None = None


class PaymentReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["APPROVED", "REJECTED"]
    notes: str | None = Field(default=None, max_length=1000)


class StarterTemplateOut(BaseModel):
    code: str
    name: str
    description: str
    primary_color: str
    accent_color: str
    vat_percent: Decimal
    service_charge_percent: Decimal
    tables: int
    categories: int
    items: int
    groups: int


class DemoAdminTokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: TenantAdminOut
    restaurant: RestaurantOut


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _admin_out(admin: PlatformAdmin) -> SuperadminOut:
    return SuperadminOut(
        id=admin.id,
        email=admin.email,
        full_name=admin.full_name,
        avatar_url=admin.avatar_url,
    )


def _tenant_admin_out(user: User | None) -> TenantAdminOut | None:
    if user is None:
        return None
    return TenantAdminOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        is_active=user.is_active,
    )


def _restaurant_out(
    restaurant: Restaurant,
    admin: User | None,
    subscription: SaasSubscription | None,
) -> SuperadminRestaurantOut:
    return SuperadminRestaurantOut(
        id=restaurant.id,
        name=restaurant.name,
        slug=restaurant.slug,
        address=restaurant.address,
        phone=restaurant.phone,
        vat_percent=restaurant.vat_percent,
        service_charge_percent=restaurant.service_charge_percent,
        primary_color=restaurant.primary_color,
        accent_color=restaurant.accent_color,
        logo_url=restaurant.logo_url,
        starter_template=restaurant.starter_template,
        is_active=restaurant.is_active,
        created_at=restaurant.created_at,
        admin=_tenant_admin_out(admin),
        subscription=subscription_summary(subscription),
    )


async def _plan_for(
    session: AsyncSession, code: str, *, active_only: bool = True
) -> SubscriptionPlan:
    statement = select(SubscriptionPlan).where(
        SubscriptionPlan.code == code.strip().upper()
    )
    if active_only:
        statement = statement.where(SubscriptionPlan.is_active.is_(True))
    plan = await session.scalar(statement)
    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown or inactive plan {code!r}",
        )
    return plan


async def _tenant_admin(
    session: AsyncSession, restaurant_id: uuid.UUID
) -> User | None:
    return await session.scalar(
        select(User)
        .where(User.restaurant_id == restaurant_id, User.role == UserRole.ADMIN)
        .order_by(User.created_at)
        .limit(1)
    )


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
@router.post("/auth/login", response_model=SuperadminLoginOut)
async def login(
    payload: SuperadminLoginIn, session: AsyncSession = Depends(get_session)
) -> SuperadminLoginOut:
    admin = await session.scalar(
        select(PlatformAdmin).where(
            func.lower(PlatformAdmin.email) == payload.email.lower().strip(),
            PlatformAdmin.is_active.is_(True),
        )
    )
    if admin is None or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token, expires_in = create_superadmin_token(
        admin_id=admin.id,
        email=admin.email,
        token_version=admin.token_version,
    )
    return SuperadminLoginOut(
        access_token=token, expires_in=expires_in, admin=_admin_out(admin)
    )


@router.get("/auth/me", response_model=SuperadminOut)
async def me(ctx: SuperadminContext = Depends(require_superadmin)) -> SuperadminOut:
    return _admin_out(ctx.admin)


@router.patch("/auth/profile", response_model=SuperadminOut)
async def update_profile(
    payload: SuperadminProfileIn,
    ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> SuperadminOut:
    admin = await session.get(PlatformAdmin, ctx.admin.id)
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    admin.full_name = payload.full_name
    await session.commit()
    await session.refresh(admin)
    return _admin_out(admin)


@router.post("/auth/password")
async def change_password(
    payload: SuperadminPasswordIn,
    ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str | int]:
    admin = await session.get(PlatformAdmin, ctx.admin.id)
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    if not verify_password(payload.current_password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The current password is incorrect",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Choose a password that is different from the current one",
        )
    # A password change ends every other session; re-issue this one so the
    # operator is not signed out in the tab they just used.
    version = admin.token_version + 1
    admin.password_hash = hash_password(payload.new_password)
    admin.token_version = version
    await session.commit()

    token, expires_in = create_superadmin_token(
        admin_id=ctx.admin.id, email=ctx.admin.email, token_version=version
    )
    return {
        "message": "Password changed. Other devices must sign in again.",
        "access_token": token,
        "expires_in": expires_in,
    }


@router.post("/auth/avatar", response_model=SuperadminOut)
async def upload_avatar(
    file: UploadFile = File(...),
    ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> SuperadminOut:
    url = await save_avatar(file=file, owner_id=ctx.admin.id)

    admin = await session.get(PlatformAdmin, ctx.admin.id)
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    admin.avatar_url = url
    await session.commit()
    await session.refresh(admin)
    return _admin_out(admin)


@router.get("/starter-templates", response_model=list[StarterTemplateOut])
async def list_starter_templates(
    _ctx: SuperadminContext = Depends(require_superadmin),
) -> list[StarterTemplateOut]:
    """The packs the create form can pick from, with their defaults."""
    return [
        StarterTemplateOut(
            code=template.code,
            name=template.name,
            description=template.description,
            primary_color=template.primary_color,
            accent_color=template.accent_color,
            vat_percent=Decimal(DEFAULT_VAT),
            service_charge_percent=Decimal(template.service_charge_percent),
            tables=11,
            categories=len(template.categories),
            items=sum(len(category.items) for category in template.categories),
            groups=len(template.groups),
        )
        for template in STARTER_TEMPLATES
    ]


# ---------------------------------------------------------------------------
# Restaurants
# ---------------------------------------------------------------------------
@router.get("/restaurants", response_model=list[SuperadminRestaurantOut])
async def list_restaurants(
    _ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> list[SuperadminRestaurantOut]:
    restaurants = (
        await session.scalars(select(Restaurant).order_by(Restaurant.name))
    ).all()
    subscriptions = {
        subscription.restaurant_id: subscription
        for subscription in (
            await session.scalars(
                select(SaasSubscription).options(
                    selectinload(SaasSubscription.plan)
                )
            )
        ).all()
    }
    admins: dict[uuid.UUID, User] = {}
    for user in (
        await session.scalars(
            select(User)
            .where(User.role == UserRole.ADMIN)
            .order_by(User.created_at)
        )
    ).all():
        admins.setdefault(user.restaurant_id, user)

    return [
        _restaurant_out(
            restaurant, admins.get(restaurant.id), subscriptions.get(restaurant.id)
        )
        for restaurant in restaurants
    ]


@router.post(
    "/restaurants",
    response_model=SuperadminRestaurantOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_restaurant(
    payload: RestaurantCreateIn,
    _ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> SuperadminRestaurantOut:
    slug = payload.slug.strip().lower()
    email = payload.admin.email.strip().lower()
    plan = await _plan_for(session, payload.plan_code)
    try:
        template = get_template(payload.template_code)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    if await session.scalar(select(Restaurant.id).where(Restaurant.slug == slug)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A restaurant with slug {slug!r} already exists",
        )
    if await session.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That admin email already belongs to another restaurant",
        )

    restaurant = Restaurant(
        name=payload.name.strip(),
        slug=slug,
        address=(payload.address or "").strip() or None,
        phone=(payload.phone or "").strip() or None,
        currency="NPR",
        vat_percent=(
            payload.vat_percent
            if payload.vat_percent is not None
            else Decimal("13.00")
        ),
        service_charge_percent=(
            payload.service_charge_percent
            if payload.service_charge_percent is not None
            else Decimal("0.00")
        ),
        is_active=True,
    )
    session.add(restaurant)
    await session.flush()

    # Tables, menu, add-ons and branding land in the same transaction as the
    # tenant, so a half-provisioned restaurant can never be visible.
    await provision_starter_pack(session, restaurant, template.code if template else None)
    if payload.vat_percent is not None:
        restaurant.vat_percent = payload.vat_percent
    if payload.service_charge_percent is not None:
        restaurant.service_charge_percent = payload.service_charge_percent

    admin = User(
        restaurant_id=restaurant.id,
        full_name=payload.admin.full_name.strip(),
        email=email,
        hashed_password=hash_password(payload.admin.password),
        role=UserRole.ADMIN,
        is_active=True,
    )
    session.add(admin)

    starts, ends, grace = new_period(duration_days=plan.duration_days)
    subscription = SaasSubscription(
        restaurant_id=restaurant.id,
        plan=plan,
        starts_at=starts,
        ends_at=ends,
        grace_ends_at=grace,
        manual_cutoff=False,
    )
    sync_status(subscription)
    session.add(subscription)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Restaurant slug or admin email is already taken",
        ) from None

    return _restaurant_out(restaurant, admin, subscription)


@router.post(
    "/restaurants/{restaurant_id}/admin-password",
    response_model=AdminPasswordResetOut,
    summary="Reset a restaurant admin's forgotten password",
)
async def reset_admin_password(
    restaurant_id: uuid.UUID,
    payload: TenantAdminPasswordIn,
    _ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> AdminPasswordResetOut:
    restaurant = await session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )
    admin = await _tenant_admin(session, restaurant.id)
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This restaurant has no admin account",
        )
    admin.hashed_password = hash_password(payload.new_password)
    admin.token_version += 1
    await session.commit()
    return AdminPasswordResetOut(
        message=f"Admin password reset for {restaurant.name.rstrip('.')}.",
        admin_email=admin.email,
    )


@router.patch(
    "/restaurants/{restaurant_id}/status",
    response_model=SuperadminRestaurantOut,
)
async def update_restaurant_status(
    restaurant_id: uuid.UUID,
    payload: RestaurantStatusIn,
    _ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> SuperadminRestaurantOut:
    restaurant = await session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )

    subscription = await session.scalar(
        select(SaasSubscription)
        .where(SaasSubscription.restaurant_id == restaurant.id)
        .options(selectinload(SaasSubscription.plan))
        # Scope the lock to the subscription itself: the eager plan/restaurant
        # joins are outer joins, which PostgreSQL refuses to lock.
        .with_for_update(of=SaasSubscription)
    )

    if payload.manual_cutoff is not None:
        if subscription is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This restaurant has no subscription to suspend",
            )
        subscription.manual_cutoff = payload.manual_cutoff
        sync_status(subscription)

    if payload.is_active is not None:
        restaurant.is_active = payload.is_active

    admin: User | None = None
    if payload.admin_password is not None:
        admin = await _tenant_admin(session, restaurant.id)
        if admin is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="This restaurant has no admin account",
            )
        admin.hashed_password = hash_password(payload.admin_password)
        admin.token_version += 1

    await session.commit()

    if admin is None:
        admin = await _tenant_admin(session, restaurant.id)
    return _restaurant_out(restaurant, admin, subscription)


# ---------------------------------------------------------------------------
# Subscriptions
# ---------------------------------------------------------------------------
@router.get("/subscriptions", response_model=list[SuperadminSubscriptionOut])
async def list_subscriptions(
    _ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> list[SuperadminSubscriptionOut]:
    subscriptions = (
        await session.scalars(
            select(SaasSubscription)
            .options(
                selectinload(SaasSubscription.plan),
                selectinload(SaasSubscription.restaurant),
            )
            .order_by(SaasSubscription.ends_at.desc())
        )
    ).all()
    return [
        SuperadminSubscriptionOut(
            id=subscription.id,
            restaurant_id=subscription.restaurant_id,
            restaurant_name=subscription.restaurant.name,
            restaurant_slug=subscription.restaurant.slug,
            plan=plan_out(subscription.plan) if subscription.plan else None,
            summary=subscription_summary(subscription),
        )
        for subscription in subscriptions
    ]


@router.post(
    "/restaurants/{restaurant_id}/subscriptions",
    response_model=SuperadminSubscriptionOut,
)
async def assign_subscription(
    restaurant_id: uuid.UUID,
    payload: AssignSubscriptionIn,
    _ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> SuperadminSubscriptionOut:
    """Assign or extend a term without a payment (comped / offline settlement).

    An explicit Superadmin assignment also clears ``manual_cutoff``: extending
    a tenant is a deliberate restore. Payment approval does *not* clear it, so
    an explicit suspension survives an automatic renewal.
    """
    restaurant = await session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )
    plan = await _plan_for(session, payload.plan_code)
    subscription = await session.scalar(
        select(SaasSubscription)
        .where(SaasSubscription.restaurant_id == restaurant.id)
        .with_for_update(of=SaasSubscription)
    )

    if subscription is None:
        starts, ends, grace = new_period(
            duration_days=plan.duration_days, now=payload.starts_at
        )
        subscription = SaasSubscription(
            restaurant=restaurant,
            plan=plan,
            starts_at=starts,
            ends_at=ends,
            grace_ends_at=grace,
            manual_cutoff=False,
        )
        session.add(subscription)
    else:
        if payload.starts_at is not None:
            starts, ends, grace = new_period(
                duration_days=plan.duration_days, now=payload.starts_at
            )
        else:
            starts, ends, grace = extended_period(
                duration_days=plan.duration_days,
                current_starts_at=subscription.starts_at,
                current_ends_at=subscription.ends_at,
            )
        subscription.plan = plan
        subscription.starts_at = starts
        subscription.ends_at = ends
        subscription.grace_ends_at = grace
        subscription.manual_cutoff = False

    sync_status(subscription)
    await session.commit()

    return SuperadminSubscriptionOut(
        id=subscription.id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        restaurant_slug=restaurant.slug,
        plan=plan_out(plan),
        summary=subscription_summary(subscription),
    )


# ---------------------------------------------------------------------------
# Payments (renewal requests)
# ---------------------------------------------------------------------------
@router.get("/payments", response_model=list[SaasPaymentOut])
async def list_payments(
    payment_status: SaasPaymentStatus | None = Query(default=None, alias="status"),
    _ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> list[SaasPaymentOut]:
    statement = select(SaasPayment).order_by(SaasPayment.created_at.desc()).limit(200)
    if payment_status is not None:
        statement = statement.where(SaasPayment.status == payment_status)
    payments = (await session.scalars(statement)).all()
    return [payment_out(payment) for payment in payments]


@router.patch("/payments/{payment_id}", response_model=SaasPaymentOut)
async def review_payment(
    payment_id: uuid.UUID,
    payload: PaymentReviewIn,
    ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> SaasPaymentOut:
    """Approve (extending the term) or reject one pending renewal claim."""
    payment = await session.scalar(
        select(SaasPayment)
        .where(SaasPayment.id == payment_id)
        # plan/restaurant/reviewer are eager outer joins; lock only this row.
        .with_for_update(of=SaasPayment)
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found"
        )
    if payment.status is not SaasPaymentStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This payment is already {payment.status.value.lower()}",
        )

    now = datetime.now(UTC)
    target = SaasPaymentStatus(payload.status)

    if target is SaasPaymentStatus.APPROVED:
        plan = payment.plan
        if plan is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The requested plan no longer exists",
            )
        subscription = await session.scalar(
            select(SaasSubscription)
            .where(SaasSubscription.restaurant_id == payment.restaurant_id)
            .with_for_update(of=SaasSubscription)
        )
        if subscription is None:
            starts, ends, grace = new_period(
                duration_days=plan.duration_days, now=now
            )
            subscription = SaasSubscription(
                restaurant_id=payment.restaurant_id,
                plan=plan,
                starts_at=starts,
                ends_at=ends,
                grace_ends_at=grace,
                manual_cutoff=False,
            )
            session.add(subscription)
            await session.flush()
        else:
            # Extend from whichever is later: now, or the unexpired end.
            starts, ends, grace = extended_period(
                duration_days=plan.duration_days,
                current_starts_at=subscription.starts_at,
                current_ends_at=subscription.ends_at,
                now=now,
            )
            subscription.plan = plan
            subscription.starts_at = starts
            subscription.ends_at = ends
            subscription.grace_ends_at = grace
            # An explicit manual cutoff survives an approval; only the
            # superadmin's status switch lifts it.
        sync_status(subscription, now=now)
        payment.subscription_id = subscription.id

    payment.status = target
    payment.reviewed_by = ctx.admin.id
    payment.reviewed_at = now
    if payload.notes is not None:
        payment.notes = payload.notes.strip() or None

    await session.commit()
    return payment_out(payment)


# ---------------------------------------------------------------------------
# Demo impersonation
# ---------------------------------------------------------------------------
@router.post("/demo-admin-token", response_model=DemoAdminTokenOut)
async def demo_admin_token(
    _ctx: SuperadminContext = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
) -> DemoAdminTokenOut:
    """A real staff ADMIN token, but only ever for ``superrestro``.

    The sandbox tenant is a normal tenant row with a normal admin login, so
    the frontend runs the same admin UI. The slug is hard-coded here: there is
    no request field that could point this at a paying customer.
    """
    restaurant = await session.scalar(
        select(Restaurant).where(
            Restaurant.slug == DEMO_SLUG, Restaurant.is_active.is_(True)
        )
    )
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sandbox tenant 'superrestro' is not provisioned; run seed.py",
        )

    admin = await session.scalar(
        select(User)
        .where(
            User.restaurant_id == restaurant.id,
            User.role == UserRole.ADMIN,
            User.is_active.is_(True),
        )
        .order_by(User.created_at)
        .limit(1)
    )
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sandbox tenant has no active admin account",
        )

    token, expires_in = create_access_token(
        user_id=admin.id,
        restaurant_id=admin.restaurant_id,
        role=admin.role,
        token_version=admin.token_version,
    )
    return DemoAdminTokenOut(
        access_token=token,
        expires_in=expires_in,
        user=TenantAdminOut(
            id=admin.id,
            full_name=admin.full_name,
            email=admin.email,
            is_active=admin.is_active,
        ),
        restaurant=RestaurantOut.model_validate(restaurant),
    )
