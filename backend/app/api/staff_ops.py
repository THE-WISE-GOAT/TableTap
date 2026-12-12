"""Operational endpoints for the staff floor: KDS feed, stock and open bills.

The SSE stream carries *events*; a kitchen display still needs a full snapshot
when it boots, when it reconnects, and as its polling fallback. These routes are
that snapshot, plus the two things a waiter does mid-service: 86 a dish and take
cash for a bill.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import (
    AuthContext,
    assert_same_tenant,
    get_active_restaurant,
    require_staff,
)
from app.core.money import quantize_npr
from app.core.pricing import compute_bill_totals
from app.db import get_session
from app.models import (
    Bill,
    MenuItem,
    Order,
    OrderStatus,
    PaymentStatus,
    Restaurant,
    TableSession,
)

router = APIRouter(tags=["staff"])

ACTIVE_ORDER_STATUSES = (
    OrderStatus.PENDING,
    OrderStatus.ACCEPTED,
    OrderStatus.PREPARING,
    OrderStatus.READY,
)

OPEN_BILL_STATUSES = (
    PaymentStatus.UNPAID,
    PaymentStatus.PENDING,
    PaymentStatus.FAILED,
)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class KdsLineOut(BaseModel):
    name: str
    name_ne: str | None = None
    quantity: int
    modifiers: list[str] = Field(default_factory=list)
    spice: str | None = None
    notes: str | None = None
    dietary_tags: list[str] = Field(default_factory=list)
    allergen_warnings: list[str] = Field(default_factory=list)
    line_total_npr: Decimal


class KdsOrderOut(BaseModel):
    id: uuid.UUID
    order_number: str
    status: str
    mode: str
    table_number: str | None
    table_label: str | None
    session_id: uuid.UUID
    notes: str | None
    # Takeaway pickup contact. Null for dine-in orders.
    customer_name: str | None = None
    customer_phone: str | None = None
    # PAID / PENDING / UNPAID / FAILED, so the pass can say "paid online"
    # or "collect Rs X" without opening another screen.
    payment_status: str
    payment_method: str | None = None
    grand_total_npr: Decimal
    amount_due_npr: Decimal
    created_at: datetime
    updated_at: datetime
    lines: list[KdsLineOut]
    subtotal_npr: Decimal


class KdsFeedOut(BaseModel):
    orders: list[KdsOrderOut]
    server_time: datetime


class ActiveBillOut(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    mode: str
    table_number: str | None
    table_label: str | None
    customer_name: str | None
    customer_phone: str | None
    status: str
    payment_method: str | None
    subtotal_npr: Decimal
    service_charge_npr: Decimal
    vat_npr: Decimal
    grand_total_npr: Decimal
    created_at: datetime
    paid_at: datetime | None


class AvailabilityIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_available: bool


class AvailabilityOut(BaseModel):
    id: uuid.UUID
    name: str
    is_available: bool


class StockItemOut(BaseModel):
    id: uuid.UUID
    name: str
    name_ne: str | None
    category_name: str
    base_price_npr: Decimal
    is_available: bool
    dietary_tags: list[str]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _kds_order(order: Order, restaurant: Restaurant) -> KdsOrderOut:
    dining_session = order.session
    table = dining_session.table if dining_session else None
    lines: list[KdsLineOut] = []
    subtotal = Decimal("0.00")

    for item in order.items:
        snapshot = item.item_snapshot or {}
        line_total = Decimal(str(snapshot.get("line_total_npr", "0.00")))
        subtotal += line_total
        lines.append(
            KdsLineOut(
                name=str(snapshot.get("name", "")),
                name_ne=snapshot.get("name_ne"),
                quantity=int(snapshot.get("quantity", item.quantity)),
                modifiers=[
                    str(modifier.get("name"))
                    for modifier in (snapshot.get("modifiers") or [])
                    if modifier.get("name")
                ],
                spice=snapshot.get("spice"),
                notes=snapshot.get("notes"),
                dietary_tags=list(snapshot.get("dietary_tags") or []),
                allergen_warnings=list(snapshot.get("allergen_warnings") or []),
                line_total_npr=line_total,
            )
        )

    bill = dining_session.bill if dining_session else None
    if bill is not None:
        grand_total = quantize_npr(bill.grand_total_npr)
        payment_status = (
            "PAID" if bill.status is PaymentStatus.COMPLETED else bill.status.value
        )
        payment_method = bill.payment_method.value if bill.payment_method else None
    else:
        # No bill yet: show the total the counter would collect right now.
        payment_status = "UNPAID"
        payment_method = None
        grand_total = compute_bill_totals(
            subtotal,
            vat_percent=restaurant.vat_percent,
            service_charge_percent=restaurant.service_charge_percent,
        ).grand_total

    is_takeaway = bool(dining_session and dining_session.table_id is None)
    return KdsOrderOut(
        id=order.id,
        order_number=order.order_number,
        status=order.status.value,
        mode="takeaway" if is_takeaway else "dine_in",
        table_number=table.table_number if table else None,
        table_label=table.label if table else None,
        session_id=order.session_id,
        notes=order.notes,
        customer_name=dining_session.customer_name if is_takeaway else None,
        customer_phone=dining_session.customer_phone if is_takeaway else None,
        payment_status=payment_status,
        payment_method=payment_method,
        grand_total_npr=grand_total,
        amount_due_npr=(
            Decimal("0.00") if payment_status == "PAID" else grand_total
        ),
        created_at=order.created_at,
        updated_at=order.updated_at,
        lines=lines,
        subtotal_npr=quantize_npr(subtotal),
    )


# ---------------------------------------------------------------------------
# KDS
# ---------------------------------------------------------------------------
@router.get(
    "/api/staff/r/{slug}/orders",
    response_model=KdsFeedOut,
    summary="Active kitchen orders (initial load and 10s polling fallback)",
)
async def list_kds_orders(
    slug: str,
    include_served: bool = Query(
        default=False, description="Include orders already served"
    ),
    limit: int = Query(default=70, ge=1, le=200),
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> KdsFeedOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    statuses = list(ACTIVE_ORDER_STATUSES)
    if include_served:
        statuses.append(OrderStatus.SERVED)

    orders = (
        await session.scalars(
            select(Order)
            .where(
                Order.restaurant_id == restaurant.id,
                Order.status.in_(statuses),
            )
            .options(
                selectinload(Order.items),
                selectinload(Order.session).selectinload(TableSession.table),
                selectinload(Order.session).selectinload(TableSession.bill),
            )
            .order_by(Order.created_at.desc())
            .limit(limit)
        )
    ).unique().all()

    # Oldest first: a kitchen works the queue head, not the tail.
    return KdsFeedOut(
        orders=[_kds_order(order, restaurant) for order in reversed(orders)],
        server_time=datetime.now(UTC),
    )


# ---------------------------------------------------------------------------
# Bills awaiting settlement
# ---------------------------------------------------------------------------
@router.get(
    "/api/staff/r/{slug}/bills",
    response_model=list[ActiveBillOut],
    summary="Bills awaiting payment (cashier panel)",
)
async def list_active_bills(
    slug: str,
    include_paid: bool = Query(default=False),
    limit: int = Query(default=60, ge=1, le=200),
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> list[ActiveBillOut]:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    query = (
        select(Bill)
        .where(Bill.restaurant_id == restaurant.id)
        .options(selectinload(Bill.session).selectinload(TableSession.table))
        .order_by(Bill.created_at.desc())
        .limit(limit)
    )
    if not include_paid:
        query = query.where(Bill.status.in_(OPEN_BILL_STATUSES))

    bills = (await session.scalars(query)).all()

    result: list[ActiveBillOut] = []
    for bill in bills:
        dining_session = bill.session
        table = dining_session.table if dining_session else None
        result.append(
            ActiveBillOut(
                id=bill.id,
                session_id=bill.session_id,
                mode="dine_in" if dining_session and dining_session.table_id else "takeaway",
                table_number=table.table_number if table else None,
                table_label=table.label if table else None,
                customer_name=dining_session.customer_name if dining_session else None,
                customer_phone=dining_session.customer_phone if dining_session else None,
                status=bill.status.value,
                payment_method=(
                    bill.payment_method.value if bill.payment_method else None
                ),
                subtotal_npr=bill.subtotal_npr,
                service_charge_npr=bill.service_charge_npr,
                vat_npr=bill.vat_npr,
                grand_total_npr=bill.grand_total_npr,
                created_at=bill.created_at,
                paid_at=bill.paid_at,
            )
        )
    return result


# ---------------------------------------------------------------------------
# Quick stock
# ---------------------------------------------------------------------------
@router.get(
    "/api/staff/r/{slug}/menu/stock",
    response_model=list[StockItemOut],
    summary="Menu items with their availability, for the 86 board",
)
async def list_stock(
    slug: str,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> list[StockItemOut]:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    items = (
        await session.scalars(
            select(MenuItem)
            .where(MenuItem.restaurant_id == restaurant.id)
            .options(selectinload(MenuItem.category))
            .order_by(MenuItem.name)
        )
    ).all()

    return [
        StockItemOut(
            id=item.id,
            name=item.name,
            name_ne=item.name_ne,
            category_name=item.category.name if item.category else "",
            base_price_npr=item.base_price_npr,
            is_available=item.is_available,
            dietary_tags=list(item.dietary_tags or []),
        )
        for item in items
    ]


@router.patch(
    "/api/staff/r/{slug}/menu/items/{item_id}/availability",
    response_model=AvailabilityOut,
    summary="Mark a dish available or sold out",
)
async def set_item_availability(
    slug: str,
    item_id: uuid.UUID,
    payload: AvailabilityIn,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> AvailabilityOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    item = await session.scalar(
        select(MenuItem).where(
            MenuItem.id == item_id,
            MenuItem.restaurant_id == restaurant.id,
        )
    )
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found"
        )

    item.is_available = payload.is_available
    await session.commit()
    return AvailabilityOut(
        id=item.id, name=item.name, is_available=item.is_available
    )
