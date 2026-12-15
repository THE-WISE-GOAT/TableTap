"""Customer menu context: one request per QR scan, cached and revalidated.

The response is compressed by ``GZipMiddleware`` and carries an ``ETag``. A
repeat scan sends ``If-None-Match`` and gets a bodyless ``304`` — on a 3G link
in a crowded restaurant that is the difference between an instant menu and a
spinner. The ETag is weak because gzip produces different bytes for the same
menu, and weak validators are correct across content codings.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import (
    assert_customer_menu_visible,
    get_active_restaurant,
    load_subscription_state,
)
from app.db import get_session
from app.models import MenuCategory, MenuItem, RestaurantTable
from app.schemas import (
    MenuCategoryOut,
    MenuContextOut,
    RestaurantOut,
    TableRefOut,
)

router = APIRouter(prefix="/api/public", tags=["public-menu"])

Mode = Literal["dine_in", "takeaway"]

CACHE_CONTROL = "public, max-age=60, stale-while-revalidate=300"


def _etag_for(body: dict) -> str:
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:40]
    return f'W/"{digest}"'


def _if_none_match_hits(header: str | None, etag: str) -> bool:
    if not header:
        return False
    candidates = [candidate.strip() for candidate in header.split(",")]
    return "*" in candidates or etag in candidates


@router.get(
    "/r/{slug}/context",
    response_model=MenuContextOut,
    responses={304: {"description": "Menu unchanged — use the cached copy"}},
    summary="Menu + table context for a QR scan",
)
async def get_context(
    slug: str,
    request: Request,
    mode: Mode = Query(..., description="dine_in requires a table token"),
    table: str | None = Query(
        default=None,
        max_length=64,
        description="The table's qr_token, taken from the printed QR",
    ),
    session: AsyncSession = Depends(get_session),
) -> Response:
    restaurant = await get_active_restaurant(session, slug)
    # A cut-off tenant takes no scans at all. Grace still shows the menu so an
    # open table can reach its bill; only ordering is blocked there.
    assert_customer_menu_visible(
        await load_subscription_state(session, restaurant.id)
    )

    table_row: RestaurantTable | None = None
    if mode == "dine_in":
        token = (table or "").strip()
        if not token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A table QR token is required for dine-in menus",
            )
        table_row = await session.scalar(
            select(RestaurantTable).where(
                RestaurantTable.restaurant_id == restaurant.id,
                RestaurantTable.qr_token == token,
                RestaurantTable.is_active.is_(True),
                RestaurantTable.is_takeaway.is_(False),
            )
        )
        if table_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="This table QR code is not valid for this restaurant",
            )

    result = await session.execute(
        select(MenuCategory)
        .where(MenuCategory.restaurant_id == restaurant.id)
        .options(
            selectinload(MenuCategory.items).selectinload(MenuItem.modifier_groups)
        )
        .order_by(MenuCategory.sort_order, MenuCategory.name)
    )
    categories = result.scalars().unique().all()

    revision: datetime = restaurant.updated_at
    for category in categories:
        revision = max(revision, category.updated_at)
        for item in category.items:
            revision = max(revision, item.updated_at)
            for group in item.modifier_groups:
                revision = max(revision, group.updated_at)
                for option in group.options:
                    revision = max(revision, option.updated_at)

    context = MenuContextOut(
        restaurant=RestaurantOut.model_validate(restaurant),
        mode=mode,
        table=(
            TableRefOut(table_number=table_row.table_number, label=table_row.label)
            if table_row is not None
            else None
        ),
        categories=[MenuCategoryOut.model_validate(c) for c in categories],
        revision=revision,
    )

    body = context.model_dump(mode="json")
    etag = _etag_for(body)
    # GZipMiddleware adds ``Vary: Accept-Encoding`` for compressed responses.
    headers = {"ETag": etag, "Cache-Control": CACHE_CONTROL}

    if _if_none_match_hits(request.headers.get("if-none-match"), etag):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)

    return JSONResponse(content=body, headers=headers)
