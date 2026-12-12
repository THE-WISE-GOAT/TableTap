"""Public host resolution for the subdomain scheme.

``<slug>.<platform_domain>`` identifies the tenant with no path prefix, and
``tabletap.<platform_domain>`` is the platform. The frontend calls this on boot
(or resolves the host itself); API clients can use it to discover the slug.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.hosts import resolve_host, tenant_base_url
from app.db import get_session
from app.models import Restaurant
from app.schemas import RestaurantOut

router = APIRouter(prefix="/api/public", tags=["public-menu"])


class HostContextOut(BaseModel):
    host: str
    mode: Literal["platform", "tenant", "unknown"]
    slug: str | None
    restaurant: RestaurantOut | None
    customer_base_url: str


@router.get(
    "/host-context",
    response_model=HostContextOut,
    summary="Resolve the tenant from the request host (or X-TableTap-Host)",
)
async def get_host_context(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> HostContextOut:
    resolution = getattr(request.state, "host_resolution", None) or resolve_host(
        request.headers.get("host"),
        request.headers.get("x-tabletap-host"),
    )

    restaurant: Restaurant | None = None
    if resolution.is_tenant and resolution.slug:
        restaurant = await session.scalar(
            select(Restaurant).where(
                Restaurant.slug == resolution.slug,
                Restaurant.is_active.is_(True),
            )
        )

    return HostContextOut(
        host=resolution.host,
        mode=resolution.kind,
        slug=resolution.slug,
        restaurant=(
            RestaurantOut.model_validate(restaurant) if restaurant is not None else None
        ),
        customer_base_url=(
            tenant_base_url(resolution.slug)
            if resolution.slug
            else settings.public_base_url.rstrip("/")
        ),
    )
