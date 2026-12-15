"""Table management and printable QR codes.

Any staff member can add a table, take one out of service, and download its QR
card: opening a new table is a floor decision, not an owner one. The QR encodes
the full customer URL including the table's ``qr_token``, so the card itself is
what authorises ordering for that table.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    assert_active_subscription,
    assert_same_tenant,
    get_active_restaurant,
    load_subscription_state,
    require_staff,
)
from app.core.qr import customer_url, png_bytes as qr_png, svg_bytes as qr_svg
from app.db import get_session
from app.models import Restaurant, RestaurantTable

router = APIRouter(prefix="/api/staff/r/{slug}/tables", tags=["tables"])


class TableOut(BaseModel):
    id: uuid.UUID
    table_number: str
    label: str | None
    is_active: bool
    is_takeaway: bool = False
    qr_token: str
    customer_url: str


class TableCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    table_number: str = Field(
        min_length=1, max_length=16, pattern=r"^[A-Za-z0-9-]+$"
    )
    label: str | None = Field(default=None, max_length=60)


class TableUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, max_length=60)
    is_active: bool | None = None


def _table_out(restaurant: Restaurant, table: RestaurantTable) -> TableOut:
    return TableOut(
        id=table.id,
        table_number=table.table_number,
        label=table.label,
        is_active=table.is_active,
        is_takeaway=table.is_takeaway,
        qr_token=table.qr_token,
        customer_url=customer_url(restaurant, table),
    )


async def _scoped_table(
    session: AsyncSession, restaurant: Restaurant, table_id: uuid.UUID
) -> RestaurantTable:
    table = await session.scalar(
        select(RestaurantTable).where(
            RestaurantTable.id == table_id,
            RestaurantTable.restaurant_id == restaurant.id,
        )
    )
    if table is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Table not found"
        )
    return table


def _attachment(name: str) -> dict[str, str]:
    return {
        "Content-Disposition": f'attachment; filename="{name}"',
        "Cache-Control": "no-store",
    }


@router.get("", response_model=list[TableOut])
async def list_tables(
    slug: str,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> list[TableOut]:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    tables = (
        await session.scalars(
            select(RestaurantTable)
            .where(RestaurantTable.restaurant_id == restaurant.id)
            .order_by(RestaurantTable.table_number)
        )
    ).all()
    return [_table_out(restaurant, table) for table in tables]


@router.post("", response_model=TableOut, status_code=status.HTTP_201_CREATED)
async def create_table(
    slug: str,
    payload: TableCreateIn,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> TableOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)

    table_number = payload.table_number.strip().upper()
    existing = await session.scalar(
        select(RestaurantTable.id).where(
            RestaurantTable.restaurant_id == restaurant.id,
            RestaurantTable.table_number == table_number,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Table {table_number} already exists",
        )

    table = RestaurantTable(
        restaurant_id=restaurant.id,
        table_number=table_number,
        label=(payload.label or "").strip() or None,
    )
    session.add(table)
    try:
        await session.commit()
    except IntegrityError:
        # Two staff can add the same number at once; the unique constraint is
        # the authority, the pre-check above only saves a round trip.
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Table {table_number} already exists",
        ) from None
    await session.refresh(table)
    return _table_out(restaurant, table)


@router.patch("/{table_id}", response_model=TableOut)
async def update_table(
    slug: str,
    table_id: uuid.UUID,
    payload: TableUpdateIn,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> TableOut:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    table = await _scoped_table(session, restaurant, table_id)

    if "label" in payload.model_fields_set:
        table.label = (payload.label or "").strip() or None
    if "is_active" in payload.model_fields_set and payload.is_active is not None:
        table.is_active = payload.is_active

    await session.commit()
    await session.refresh(table)
    return _table_out(restaurant, table)


@router.get(
    "/{table_id}/qr.svg",
    response_class=Response,
    responses={200: {"content": {"image/svg+xml": {}}}},
    summary="Download a vector QR card (print at any size)",
)
async def table_qr_svg(
    slug: str,
    table_id: uuid.UUID,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> Response:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    # Downloading a QR is how a cut-off tenant would keep putting cards on
    # tables, so it counts as a write even though the verb is GET.
    assert_active_subscription(
        await load_subscription_state(session, restaurant.id)
    )
    table = await _scoped_table(session, restaurant, table_id)

    return Response(
        content=qr_svg(customer_url(restaurant, table)),
        media_type="image/svg+xml",
        headers=_attachment(f"{restaurant.slug}-table-{table.table_number}.svg"),
    )


@router.get(
    "/{table_id}/qr.png",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}},
    summary="Download a high-resolution PNG QR card",
)
async def table_qr_png(
    slug: str,
    table_id: uuid.UUID,
    size: int = Query(default=1024, ge=512, le=4096, description="Minimum width/height in px"),
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> Response:
    restaurant = await get_active_restaurant(session, slug)
    assert_same_tenant(ctx, restaurant)
    assert_active_subscription(
        await load_subscription_state(session, restaurant.id)
    )
    table = await _scoped_table(session, restaurant, table_id)

    return Response(
        content=qr_png(customer_url(restaurant, table), min_size=size),
        media_type="image/png",
        headers=_attachment(f"{restaurant.slug}-table-{table.table_number}.png"),
    )
