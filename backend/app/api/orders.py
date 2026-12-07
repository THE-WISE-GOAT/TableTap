"""Order placement and the staff live stream.

Pricing is entirely server-side: the request carries menu item ids, quantities
and modifier ids, but no prices. Anything the client might claim about totals is
rejected outright (``extra="forbid"``) and the stored snapshots are the only
record the bill will read.

New orders are published to staff tabs over SSE. The broker is in-process, so
this assumes a single API worker; see ``app/core/realtime.py``.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, Integer, cast, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import (
    AuthContext,
    assert_customer_can_order,
    assert_same_tenant,
    get_active_restaurant,
    load_subscription_state,
    require_staff,
    require_staff_sse,
    require_unexpired_tenant_mutation,
)
from app.core.money import quantize_npr
from app.core.pricing import PricingError, price_line
from app.core.realtime import broker, format_sse
from app.db import SessionLocal, get_session
from app.models import (
    MenuItem,
    ModifierGroup,
    Order,
    OrderItem,
    OrderStatus,
    RestaurantTable,
    SessionStatus,
    TableSession,
)
from app.models import OrderType

router = APIRouter(tags=["orders"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class OrderItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    menu_item_id: uuid.UUID
    quantity: int = Field(default=1, ge=1, le=99)
    modifier_option_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    spice: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=280)


class OrderCreateIn(BaseModel):
    """No price, no total, no restaurant id — those are ours to compute."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["dine_in", "takeaway"]
    table_token: str | None = Field(default=None, max_length=64)
    customer_name: str | None = Field(default=None, max_length=120)
    customer_phone: str | None = Field(default=None, max_length=24)
    notes: str | None = Field(default=None, max_length=500)
    # Client-generated per submission attempt. Replaying it returns the order
    # that was created the first time instead of cooking the food twice.
    idempotency_key: str | None = Field(
        default=None,
        min_length=8,
        max_length=64,
        description="Stable key for this cart submission; a replay is deduped",
    )
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)


class OrderItemOut(BaseModel):
    id: uuid.UUID
    menu_item_id: uuid.UUID | None
    quantity: int
    item_snapshot: dict


class OrderOut(BaseModel):
    id: uuid.UUID
    order_number: str
    status: str
    session_id: uuid.UUID
    table_number: str | None
    mode: str
    subtotal_npr: Decimal
    item_count: int
    items: list[OrderItemOut]
    created_at: datetime


class StatusUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: OrderStatus


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.ACCEPTED, OrderStatus.CANCELLED},
    OrderStatus.ACCEPTED: {OrderStatus.PREPARING, OrderStatus.CANCELLED},
    OrderStatus.PREPARING: {OrderStatus.READY, OrderStatus.CANCELLED},
    OrderStatus.READY: {OrderStatus.SERVED, OrderStatus.CANCELLED},
    OrderStatus.SERVED: set(),
    OrderStatus.CANCELLED: set(),
}


def _order_out(order: Order, table_number: str | None, mode: str) -> OrderOut:
    subtotal = Decimal("0.00")
    item_count = 0
    for item in order.items:
        subtotal += Decimal(str(item.item_snapshot.get("line_total_npr", "0")))
        item_count += int(item.item_snapshot.get("quantity", item.quantity))
    return OrderOut(
        id=order.id,
        order_number=order.order_number,
        status=order.status.value,
        session_id=order.session_id,
        table_number=table_number,
        mode=mode,
        subtotal_npr=quantize_npr(subtotal),
        item_count=item_count,
        items=[
            OrderItemOut(
                id=item.id,
                menu_item_id=item.menu_item_id,
                quantity=item.quantity,
                item_snapshot=item.item_snapshot,
            )
            for item in order.items
        ],
        created_at=order.created_at,
    )


async def _existing_order(
    session: AsyncSession, restaurant_id: uuid.UUID, idempotency_key: str
) -> Order | None:
    """The order an earlier submission with this key already created, if any."""
    return await session.scalar(
        select(Order)
        .where(
            Order.restaurant_id == restaurant_id,
            Order.idempotency_key == idempotency_key,
        )
        .options(
            selectinload(Order.items),
            selectinload(Order.session).selectinload(TableSession.table),
        )
    )


def _existing_order_out(order: Order) -> OrderOut:
    table_number = order.session.table.table_number if order.session.table else None
    mode = "dine_in" if order.session.table_id else "takeaway"
    return _order_out(order, table_number, mode)


async def _next_order_number(session: AsyncSession, restaurant_id: uuid.UUID) -> str:
    """Per-tenant human order number (0001, 0002, …), serialised by an advisory lock."""
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:tenant))"),
        {"tenant": str(restaurant_id)},
    )
    highest = await session.scalar(
        select(
            func.coalesce(func.max(cast(Order.order_number, Integer)), 0)
        ).where(Order.restaurant_id == restaurant_id)
    )
    return f"{int(highest or 0) + 1:04d}"


async def _active_session(
    session: AsyncSession, restaurant_id: uuid.UUID, table: RestaurantTable | None
) -> TableSession | None:
    if table is None:
        return None

    # Lock the table row so "find or create the OPEN session" is atomic per
    # table: two diners scanning the same QR at once attach to one session and
    # therefore one bill. The lock is held until this request commits.
    await session.execute(
        select(RestaurantTable.id)
        .where(RestaurantTable.id == table.id)
        .with_for_update()
    )
    return await session.scalar(
        select(TableSession)
        .where(
            TableSession.restaurant_id == restaurant_id,
            TableSession.table_id == table.id,
            TableSession.status.in_([SessionStatus.OPEN, SessionStatus.BILL_REQUESTED]),
        )
        .order_by(TableSession.created_at.desc())
        .limit(1)
    )


def _publish_order(order: Order, table_number: str | None, event: str) -> None:
    broker.publish(
        order.restaurant_id,
        event,
        {
            "order_id": str(order.id),
            "order_number": order.order_number,
            "status": order.status.value,
            "session_id": str(order.session_id),
            "table_number": table_number,
            "item_count": sum(
                int(item.item_snapshot.get("quantity", item.quantity))
                for item in order.items
            ),
            "subtotal_npr": f"{quantize_npr(sum((Decimal(str(i.item_snapshot.get('line_total_npr', '0'))) for i in order.items), Decimal('0.00'))):.2f}",
        },
        event_id=str(order.id),
    )


# ---------------------------------------------------------------------------
# Customer: place an order
# ---------------------------------------------------------------------------
@router.post(
    "/api/public/r/{slug}/orders",
    response_model=OrderOut,
    status_code=status.HTTP_201_CREATED,
    summary="Place an order (prices recomputed server-side)",
)
async def create_order(
    slug: str,
    payload: OrderCreateIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> OrderOut:
    restaurant = await get_active_restaurant(session, slug)
    restaurant_id = restaurant.id

    # A retry after a timeout must not create a second order: the first one may
    # already exist server-side even though the browser never saw the response.
    if payload.idempotency_key:
        existing = await _existing_order(
            session, restaurant_id, payload.idempotency_key
        )
        if existing is not None:
            response.status_code = status.HTTP_200_OK
            return _existing_order_out(existing)

    # No new tickets once the term ends — grace included. Replays above are
    # exempt because they are not new business.
    assert_customer_can_order(
        await load_subscription_state(session, restaurant_id)
    )

    table: RestaurantTable | None = None
    if payload.mode == "dine_in":
        token = (payload.table_token or "").strip()
        if not token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A table QR token is required for dine-in orders",
            )
        table = await session.scalar(
            select(RestaurantTable).where(
                RestaurantTable.restaurant_id == restaurant.id,
                RestaurantTable.qr_token == token,
                RestaurantTable.is_active.is_(True),
            )
        )
        if table is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="This table QR code is not valid for this restaurant",
            )
    elif payload.table_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Takeaway orders do not use a table token",
        )

    item_ids = {line.menu_item_id for line in payload.items}
    menu_items = (
        await session.scalars(
            select(MenuItem)
            .where(
                MenuItem.restaurant_id == restaurant.id,
                MenuItem.id.in_(item_ids),
            )
            .options(
                selectinload(MenuItem.modifier_groups).selectinload(
                    ModifierGroup.options
                )
            )
        )
    ).unique().all()
    by_id = {item.id: item for item in menu_items}

    missing = sorted(str(item_id) for item_id in item_ids if item_id not in by_id)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unknown menu item(s): " + ", ".join(missing),
        )

    try:
        priced = [
            price_line(
                by_id[line.menu_item_id],
                quantity=line.quantity,
                option_ids=line.modifier_option_ids,
                spice=line.spice,
                notes=line.notes,
            )
            for line in payload.items
        ]
    except PricingError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    dining_session = await _active_session(session, restaurant_id, table)
    if dining_session is None:
        try:
            # Savepoint: if another worker created the OPEN session between the
            # lookup and this insert, the partial unique index rejects ours and
            # we attach to theirs instead of failing the order.
            async with session.begin_nested():
                dining_session = TableSession(
                    restaurant_id=restaurant_id,
                    table_id=table.id if table else None,
                    order_type=OrderType.DINE_IN if table else OrderType.TAKEAWAY,
                    customer_name=(payload.customer_name or "").strip() or None,
                    customer_phone=(payload.customer_phone or "").strip() or None,
                    status=SessionStatus.OPEN,
                )
                session.add(dining_session)
                await session.flush()
        except IntegrityError:
            dining_session = await _active_session(session, restaurant_id, table)
            if dining_session is None:
                raise

    try:
        order = Order(
            restaurant_id=restaurant_id,
            session_id=dining_session.id,
            order_number=await _next_order_number(session, restaurant_id),
            idempotency_key=payload.idempotency_key,
            status=OrderStatus.PENDING,
            notes=(payload.notes or "").strip() or None,
        )
        session.add(order)
        await session.flush()

        for line in priced:
            session.add(
                OrderItem(
                    restaurant_id=restaurant_id,
                    order_id=order.id,
                    menu_item_id=uuid.UUID(line.snapshot["menu_item_id"]),
                    quantity=line.snapshot["quantity"],
                    item_snapshot=line.snapshot,
                )
            )

        await session.commit()
    except IntegrityError:
        # Two identical submissions raced past the lookup above. The unique
        # (restaurant_id, idempotency_key) constraint kept the duplicate out;
        # return the winner and do not publish a second kitchen event.
        await session.rollback()
        existing = (
            await _existing_order(
                session, restaurant_id, payload.idempotency_key
            )
            if payload.idempotency_key
            else None
        )
        if existing is None:
            raise
        response.status_code = status.HTTP_200_OK
        return _existing_order_out(existing)

    await session.refresh(order, attribute_names=["items", "created_at", "order_number"])

    table_number = table.table_number if table else None
    _publish_order(order, table_number, "order.created")
    return _order_out(order, table_number, payload.mode)


# ---------------------------------------------------------------------------
# Staff: status transitions
# ---------------------------------------------------------------------------
@router.patch(
    "/api/staff/orders/{order_id}/status",
    response_model=OrderOut,
    summary="Accept, prepare, serve or cancel an order",
)
async def update_order_status(
    order_id: uuid.UUID,
    payload: StatusUpdateIn,
    _plan_gate: None = Depends(require_unexpired_tenant_mutation),
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> OrderOut:
    order = await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.restaurant_id == ctx.restaurant_id)
        .options(
            selectinload(Order.items),
            selectinload(Order.session).selectinload(TableSession.table),
        )
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Order not found"
        )

    changed = payload.status is not order.status
    if changed:
        allowed = ALLOWED_TRANSITIONS.get(order.status, set())
        if payload.status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot move an order from {order.status.value} to "
                    f"{payload.status.value}"
                ),
            )
        order.status = payload.status
        await session.commit()

    table_number = order.session.table.table_number if order.session.table else None
    mode = "dine_in" if order.session.table_id else "takeaway"
    if changed:
        _publish_order(order, table_number, "order.status")
    return _order_out(order, table_number, mode)


# ---------------------------------------------------------------------------
# Staff: live order stream
# ---------------------------------------------------------------------------
@router.get(
    "/api/staff/r/{slug}/stream",
    summary="Server-Sent Events stream of new orders and status changes",
    response_class=StreamingResponse,
)
async def staff_stream(
    slug: str,
    request: Request,
    ctx: AuthContext = Depends(require_staff_sse),
) -> StreamingResponse:
    # A short-lived session: do not pin a pooled connection for the life of
    # a stream that may stay open all evening.
    async with SessionLocal() as lookup:
        restaurant = await get_active_restaurant(lookup, slug)
    assert_same_tenant(ctx, restaurant)

    queue = broker.subscribe(restaurant.id)

    async def event_generator():
        try:
            yield "retry: 3000\n\n"
            yield format_sse(
                "ready",
                {
                    "restaurant": restaurant.slug,
                    "connected_at": datetime.now(UTC).isoformat(),
                },
            )
            while True:
                if await request.is_disconnected():
                    break
                try:
                    frame = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    # Comment frame keeps proxies and phone radios awake.
                    yield ": ping\n\n"
                    continue
                yield frame
        finally:
            broker.unsubscribe(restaurant.id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
