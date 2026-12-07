"""TableTap API entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import mimetypes
from pathlib import Path

from fastapi import Depends, FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import (
    admin,
    admin_menu,
    admin_subscription,
    auth,
    billing,
    orders,
    public_menu,
    staff_ops,
    superadmin,
    tables,
)
from app.api.deps import require_active_tenant_mutation
from app.core.config import settings
from app.db import engine, get_session

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger("tabletap")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s in %s mode", settings.app_name, settings.env)
    yield
    await engine.dispose()
    logger.info("Database connections closed")


app = FastAPI(
    title="TableTap API",
    version="0.2.0",
    description=(
        "Multi-tenant QR ordering and billing API. Menu prices and bill totals are "
        "NPR decimals, computed server-side."
    ),
    lifespan=lifespan,
    # The schema is a development aid, not a public contract. Production keeps
    # the surface to the documented routes only.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

# Added first so CORS ends up outermost: error responses must carry CORS headers
# too, and browsers need them on 4xx to surface the real problem.
app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["ETag", "Content-Disposition"],
)

app.include_router(auth.router)
app.include_router(public_menu.router)
app.include_router(orders.router)
app.include_router(billing.router)
app.include_router(superadmin.router)
app.include_router(admin_subscription.router)

# Write guard: menu edits, table changes, QR generation and staff management
# are refused once the paid term ends (grace included). GETs stay open above
# this layer so analytics, VAT exports and the subscription screen keep
# working for an expired tenant.
app.include_router(tables.router, dependencies=[Depends(require_active_tenant_mutation)])
app.include_router(
    staff_ops.router, dependencies=[Depends(require_active_tenant_mutation)]
)
app.include_router(
    admin_menu.router, dependencies=[Depends(require_active_tenant_mutation)]
)
app.include_router(admin.router, dependencies=[Depends(require_active_tenant_mutation)])

# Dish photos are re-encoded to WebP on upload and served from disk. The
# directory is created eagerly so the first upload never races the mount.
mimetypes.add_type("image/webp", ".webp")
media_root = Path(settings.media_root)
media_root.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=media_root), name="media")


class ImmutableStaticFiles(StaticFiles):
    """Static files whose names are stable but whose content is versioned by URL.

    A replacement photo is written under the same filename, so the API appends
    ``?v=<updated_at>`` to its URLs. That makes a one-month ``immutable`` cache
    safe: a changed image has a new URL, and an old URL never changes again.
    """

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = (
                "public, max-age=2592000, immutable"
            )
        return response


uploads_root = Path(settings.uploads_root)
uploads_root.mkdir(parents=True, exist_ok=True)
app.mount(
    "/uploads",
    ImmutableStaticFiles(directory=uploads_root),
    name="uploads",
)


@app.get("/health", tags=["ops"])
async def health(response: Response, session: AsyncSession = Depends(get_session)):
    """Liveness + database readiness probe used by Docker and uptime checks."""
    try:
        await session.execute(text("SELECT 1"))
        database = "ok"
    except Exception:  # pragma: no cover - reported, not raised
        logger.exception("Database health check failed")
        database = "unavailable"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ok" if database == "ok" else "degraded",
        "service": settings.app_name,
        "env": settings.env,
        "database": database,
    }


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"service": "TableTap API", "docs": "/docs", "health": "/health"}
