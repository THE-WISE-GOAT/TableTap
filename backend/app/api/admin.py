"""Owner console: staff accounts, restaurant settings and daily analytics."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Numeric, cast, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import (
    AuthContext,
    assert_same_tenant,
    get_active_restaurant,
    require_admin,
)
from app.core.config import settings
from app.core.money import quantize_npr
from app.core.security import hash_password
from app.db import get_session
from app.models import (
    Bill,
    Order,
    OrderStatus,
    OrderItem,
    PaymentStatus,
    Restaurant,
    TableSession,
    User,
    UserRole,
)

router = APIRouter(tags=["admin"])

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class StaffMemberOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime


class StaffCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=120)
    email: str = Field(max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.STAFF


class StaffPatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    role: UserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class StaffPasswordResetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_password: str = Field(min_length=8, max_length=128)


class SettingsOut(BaseModel):
    name: str
    slug: str
    currency: str
    vat_percent: Decimal
    service_charge_percent: Decimal
    primary_color: str
    accent_color: str
    logo_url: str | None
    receipt_header: str | None
    receipt_footer: str | None
    esewa_product_code: str | None
    esewa_secret_key_set: bool
    khalti_secret_key_set: bool
    esewa_env: str
    khalti_env: str


class SettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vat_percent: Decimal | None = Field(default=None, ge=0, le=100)
    service_charge_percent: Decimal | None = Field(default=None, ge=0, le=100)
    primary_color: str | None = Field(
        default=None, max_length=9, pattern=r"^#[0-9a-fA-F]{6}$"
    )
    accent_color: str | None = Field(
        default=None, max_length=9, pattern=r"^#[0-9a-fA-F]{6}$"
    )
    logo_url: str | None = Field(default=None, max_length=500)
    receipt_header: str | None = Field(default=None, max_length=160)
    receipt_footer: str | None = Field(default=None, max_length=240)
    esewa_product_code: str | None = Field(default=None, max_length=64)
    # Secrets are write-only: null/absent leaves the stored value untouched,
    # an empty string clears it.
    esewa_secret_key: str | None = Field(default=None, max_length=255)
    khalti_secret_key: str | None = Field(default=None, max_length=255)


class TopDishOut(BaseModel):
    name: str
    quantity: int
    revenue_npr: Decimal


class AnalyticsOut(BaseModel):
    date: str
    timezone: str
    currency: str
    revenue_npr: Decimal
    paid_bills: int
    orders: int
    items_sold: int
    average_bill_npr: Decimal
    dine_in_npr: Decimal
    takeaway_npr: Decimal
    service_charge_npr: Decimal
    vat_npr: Decimal
    top_dishes: list[TopDishOut]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _staff_out(user: User) -> StaffMemberOut:
    return StaffMemberOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role.value,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def _settings_out(restaurant: Restaurant) -> SettingsOut:
    return SettingsOut(
        name=restaurant.name,
        slug=restaurant.slug,
        currency=restaurant.currency,
        vat_percent=restaurant.vat_percent,
        service_charge_percent=restaurant.service_charge_percent,
        primary_color=restaurant.primary_color,
        accent_color=restaurant.accent_color,
        logo_url=restaurant.logo_url,
        receipt_header=restaurant.receipt_header,
        receipt_footer=restaurant.receipt_footer,
        esewa_product_code=restaurant.esewa_product_code,
        esewa_secret_key_set=bool(restaurant.esewa_secret_key),
        khalti_secret_key_set=bool(restaurant.khalti_secret_key),
        esewa_env=settings.esewa_env,
        khalti_env=settings.khalti_env,
    )


def _day_window(day: date) -> tuple[datetime, datetime]:
    tz = ZoneInfo(settings.default_timezone)
    start_local = datetime.combine(day, time.min, tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


async def _build_analytics(
    session: AsyncSession, restaurant: Restaurant, day: date
) -> AnalyticsOut:
    start, end = _day_window(day)

    bills = (
        await session.scalars(
            select(Bill)
            .where(
                Bill.restaurant_id == restaurant.id,
                Bill.status == PaymentStatus.COMPLETED,
                Bill.paid_at.is_not(None),
                Bill.paid_at >= start,
                Bill.paid_at < end,
            )
            .options(selectinload(Bill.session))
        )
    ).all()

    revenue = Decimal("0.00")
    dine_in = Decimal("0.00")
    takeaway = Decimal("0.00")
    service_charge = Decimal("0.00")
    vat = Decimal("0.00")

    for bill in bills:
        revenue += Decimal(bill.grand_total_npr)
        service_charge += Decimal(bill.service_charge_npr)
        vat += Decimal(bill.vat_npr)
        if bill.session is not None and bill.session.order_type.value == "DINE_IN":
            dine_in += Decimal(bill.grand_total_npr)
        else:
            takeaway += Decimal(bill.grand_total_npr)

    filters = (
        Bill.restaurant_id == restaurant.id,
        Bill.status == PaymentStatus.COMPLETED,
        Bill.paid_at.is_not(None),
        Bill.paid_at >= start,
        Bill.paid_at < end,
    )

    order_count = await session.scalar(
        select(func.count(distinct(Order.id)))
        .join(Bill, Bill.session_id == Order.session_id)
        .where(*filters, Order.status != OrderStatus.CANCELLED)
    )

    name_expr = OrderItem.item_snapshot["name"].astext
    quantity_expr = cast(OrderItem.item_snapshot["quantity"].astext, Numeric(12, 0))
    line_expr = cast(
        OrderItem.item_snapshot["line_total_npr"].astext, Numeric(12, 2)
    )

    rows = (
        await session.execute(
            select(
                name_expr.label("name"),
                func.coalesce(func.sum(quantity_expr), 0).label("quantity"),
                func.coalesce(func.sum(line_expr), 0).label("revenue"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .join(Bill, Bill.session_id == Order.session_id)
            .where(*filters, Order.status != OrderStatus.CANCELLED)
            .group_by(name_expr)
            .order_by(func.sum(quantity_expr).desc(), name_expr)
            .limit(10)
        )
    ).all()

    top_dishes = [
        TopDishOut(
            name=str(row.name or "Unknown"),
            quantity=int(row.quantity or 0),
            revenue_npr=quantize_npr(row.revenue or 0),
        )
        for row in rows
    ]

    items_sold = await session.scalar(
        select(func.coalesce(func.sum(quantity_expr), 0))
        .join(Order, Order.id == OrderItem.order_id)
        .join(Bill, Bill.session_id == Order.session_id)
        .where(*filters, Order.status != OrderStatus.CANCELLED)
    )

    paid_bills = len(bills)
    return AnalyticsOut(
        date=day.isoformat(),
        timezone=settings.default_timezone,
        currency=restaurant.currency,
        revenue_npr=quantize_npr(revenue),
        paid_bills=paid_bills,
        orders=int(order_count or 0),
        items_sold=int(items_sold or 0),
        average_bill_npr=(
            quantize_npr(revenue / paid_bills) if paid_bills else Decimal("0.00")
        ),
        dine_in_npr=quantize_npr(dine_in),
        takeaway_npr=quantize_npr(takeaway),
        service_charge_npr=quantize_npr(service_charge),
        vat_npr=quantize_npr(vat),
        top_dishes=top_dishes,
    )


# ---------------------------------------------------------------------------
# Staff accounts
# ---------------------------------------------------------------------------
@router.get(
    "/api/admin/r/{slug}/staff",
    response_model=list[StaffMemberOut],
    summary="Cooks, cashiers and owners of this restaurant",
)
async def list_staff(
    slug: str,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> list[StaffMemberOut]:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    users = (
        await session.scalars(
            select(User)
            .where(User.restaurant_id == restaurant.id)
            .order_by(User.role, User.full_name)
        )
    ).all()
    return [_staff_out(user) for user in users]


@router.post(
    "/api/admin/r/{slug}/staff",
    response_model=StaffMemberOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_staff(
    slug: str,
    payload: StaffCreateIn,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> StaffMemberOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    email = payload.email.strip().lower()
    # Global, not per tenant: one email is one login and one restaurant.
    existing = await session.scalar(select(User.id).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "That email is already in use. One email can belong to only "
                "one restaurant."
            ),
        )

    user = User(
        restaurant_id=restaurant.id,
        full_name=payload.full_name.strip(),
        email=email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return _staff_out(user)


@router.post(
    "/api/admin/staff/{user_id}/password",
    response_model=StaffMemberOut,
    summary="Reset a team member's forgotten password",
)
async def reset_staff_password(
    user_id: uuid.UUID,
    payload: StaffPasswordResetIn,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> StaffMemberOut:
    """Owner-only reset, scoped to the admin's own restaurant.

    Targets a STAFF account only: admins change their own password from the
    profile dialog, so one owner cannot take over another admin login here.
    """
    user = await session.scalar(
        select(User).where(
            User.id == user_id, User.restaurant_id == ctx.restaurant_id
        )
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found"
        )
    if user.role is not UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only staff passwords can be reset here. An admin changes their own password from Profile.",
        )
    if user.id == ctx.user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Change your own password from your profile",
        )

    user.hashed_password = hash_password(payload.new_password)
    # The staff member's existing tokens stop working on their next request.
    user.token_version += 1
    await session.commit()
    await session.refresh(user)
    return _staff_out(user)


@router.patch("/api/admin/staff/{user_id}", response_model=StaffMemberOut)
async def update_staff(
    user_id: uuid.UUID,
    payload: StaffPatchIn,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> StaffMemberOut:
    user = await session.scalar(
        select(User).where(
            User.id == user_id, User.restaurant_id == ctx.restaurant_id
        )
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found"
        )

    is_self = user.id == ctx.user.id
    if is_self and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot disable your own account",
        )
    if is_self and payload.role is UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own admin role",
        )
    if payload.password is not None:
        # The general edit route must not become a second, weaker password
        # reset: it could take over another admin's account.
        if is_self:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Change your own password from your profile",
            )
        if user.role is not UserRole.STAFF:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Only staff passwords can be reset here. An admin changes "
                    "their own password from Profile."
                ),
            )

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password is not None:
        user.hashed_password = hash_password(payload.password)
        user.token_version += 1

    await session.commit()
    await session.refresh(user)
    return _staff_out(user)


# ---------------------------------------------------------------------------
# Restaurant settings
# ---------------------------------------------------------------------------
@router.get(
    "/api/admin/r/{slug}/settings",
    response_model=SettingsOut,
    summary="VAT, service charge and gateway configuration (secrets masked)",
)
async def get_settings(
    slug: str,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> SettingsOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    return _settings_out(restaurant)


@router.patch("/api/admin/r/{slug}/settings", response_model=SettingsOut)
async def update_settings(
    slug: str,
    payload: SettingsIn,
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> SettingsOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    fields = payload.model_fields_set
    if payload.vat_percent is not None:
        restaurant.vat_percent = quantize_npr(payload.vat_percent)
    if payload.service_charge_percent is not None:
        restaurant.service_charge_percent = quantize_npr(
            payload.service_charge_percent
        )
    if payload.primary_color is not None:
        restaurant.primary_color = payload.primary_color.lower()
    if payload.accent_color is not None:
        restaurant.accent_color = payload.accent_color.lower()
    if "logo_url" in fields:
        restaurant.logo_url = (payload.logo_url or "").strip() or None
    if "receipt_header" in fields:
        restaurant.receipt_header = (payload.receipt_header or "").strip() or None
    if "receipt_footer" in fields:
        restaurant.receipt_footer = (payload.receipt_footer or "").strip() or None
    if "esewa_product_code" in fields:
        restaurant.esewa_product_code = (
            (payload.esewa_product_code or "").strip() or None
        )
    if "esewa_secret_key" in fields and payload.esewa_secret_key is not None:
        restaurant.esewa_secret_key = payload.esewa_secret_key.strip() or None
    if "khalti_secret_key" in fields and payload.khalti_secret_key is not None:
        restaurant.khalti_secret_key = payload.khalti_secret_key.strip() or None

    await session.commit()
    await session.refresh(restaurant)
    return _settings_out(restaurant)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
@router.get(
    "/api/admin/r/{slug}/analytics",
    response_model=AnalyticsOut,
    summary="Revenue, channel split and best sellers for one day",
)
async def get_analytics(
    slug: str,
    day: date | None = Query(default=None, alias="date"),
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> AnalyticsOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    target = day or datetime.now(ZoneInfo(settings.default_timezone)).date()
    return await _build_analytics(session, restaurant, target)


@router.get(
    "/api/admin/r/{slug}/analytics/export.csv",
    summary="The same day's analytics as a CSV download",
)
async def export_analytics_csv(
    slug: str,
    day: date | None = Query(default=None, alias="date"),
    ctx: AuthContext = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> Response:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    target = day or datetime.now(ZoneInfo(settings.default_timezone)).date()
    data = await _build_analytics(session, restaurant, target)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["TableTap daily report"])
    writer.writerow(["Restaurant", restaurant.name])
    writer.writerow(["Date", data.date])
    writer.writerow(["Timezone", data.timezone])
    writer.writerow(["Currency", data.currency])
    writer.writerow([])
    writer.writerow(["Metric", "Value"])
    writer.writerow(["Revenue (NPR)", f"{data.revenue_npr:.2f}"])
    writer.writerow(["Paid bills", data.paid_bills])
    writer.writerow(["Orders", data.orders])
    writer.writerow(["Items sold", data.items_sold])
    writer.writerow(["Average bill (NPR)", f"{data.average_bill_npr:.2f}"])
    writer.writerow(["Dine-in revenue (NPR)", f"{data.dine_in_npr:.2f}"])
    writer.writerow(["Takeaway revenue (NPR)", f"{data.takeaway_npr:.2f}"])
    writer.writerow(["Service charge (NPR)", f"{data.service_charge_npr:.2f}"])
    writer.writerow(["VAT (NPR)", f"{data.vat_npr:.2f}"])
    writer.writerow([])
    writer.writerow(["Top dishes", "Quantity", "Revenue (NPR)"])
    for dish in data.top_dishes:
        writer.writerow([dish.name, dish.quantity, f"{dish.revenue_npr:.2f}"])

    filename = f"{restaurant.slug}-analytics-{data.date}.csv"
    return Response(
        content="\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
