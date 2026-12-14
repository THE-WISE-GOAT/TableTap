"""Shared request dependencies: tenant resolution and role/plan guards.

Two identity families exist and never overlap:

* **staff** — a ``users`` row plus ``scope=staff``; ``restaurant_id`` and
  ``role`` are signed into the token and re-checked against the database.
* **superadmin** — a ``platform_admins`` row plus ``scope=superadmin``; no
  tenant claims at all.

The SaaS guards below answer one question on every call: is this restaurant's
subscription active, in its grace period, or cut off? Reads stay available to
staff so an owner never loses historical bills, VAT exports or the renewal
screen; only writes are blocked.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenError, decode_access_token
from app.core.subscriptions import evaluate_state
from app.db import SessionLocal, get_session
from app.models import (
    PlatformAdmin,
    Restaurant,
    SaasSubscription,
    SubscriptionPlan,
    SubscriptionStatus,
    User,
    UserRole,
)

bearer_scheme = HTTPBearer(auto_error=False, description="Staff access token")

UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated",
    headers={"WWW-Authenticate": "Bearer"},
)


@dataclass(slots=True)
class AuthContext:
    """The authenticated staff member and the tenant they belong to."""

    user: User
    restaurant_id: uuid.UUID
    role: UserRole

    @property
    def is_admin(self) -> bool:
        return self.role is UserRole.ADMIN


@dataclass(slots=True)
class SuperadminContext:
    """A platform operator. Never carries a restaurant scope."""

    admin: PlatformAdmin


async def get_active_restaurant(session: AsyncSession, slug: str) -> Restaurant:
    """Resolve a public tenant by slug. Unknown and inactive tenants are 404."""
    restaurant = await session.scalar(
        select(Restaurant).where(
            Restaurant.slug == slug.lower().strip(),
            Restaurant.is_active.is_(True),
        )
    )
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )
    return restaurant


async def _authenticate(token: str) -> AuthContext:
    """Verify a token against the database in a short-lived session.

    Deliberately not ``Depends(get_session)``: an SSE connection can stay open
    all evening and must not pin a pooled database connection while it does.
    """
    try:
        claims = decode_access_token(token)
    except TokenError as exc:
        raise UNAUTHORIZED from exc

    if claims.get("scope") != "staff":
        raise UNAUTHORIZED

    try:
        user_id = uuid.UUID(str(claims["sub"]))
        restaurant_id = uuid.UUID(str(claims["restaurant_id"]))
    except (KeyError, ValueError) as exc:
        raise UNAUTHORIZED from exc

    try:
        token_version = int(claims.get("ver", 0))
    except (TypeError, ValueError) as exc:
        raise UNAUTHORIZED from exc

    async with SessionLocal() as session:
        user = await session.get(User, user_id)
    if (
        user is None
        or not user.is_active
        or user.restaurant_id != restaurant_id
        or claims.get("role") != user.role.value
        or token_version != user.token_version
    ):
        raise UNAUTHORIZED

    return AuthContext(user=user, restaurant_id=restaurant_id, role=user.role)


async def require_staff(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthContext:
    """Any active staff member of the token's tenant."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UNAUTHORIZED
    return await _authenticate(credentials.credentials)


async def require_staff_sse(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    token: str | None = Query(
        default=None,
        description="Access token for EventSource clients that cannot set headers",
        include_in_schema=False,
    ),
) -> AuthContext:
    """Staff guard for SSE.

    ``EventSource`` cannot set an Authorization header, so the stream endpoint
    accepts ``?token=``. Query strings end up in proxy logs, which is why this
    is limited to the stream and why access tokens live only 15 minutes.
    """
    raw = credentials.credentials if credentials is not None else token
    if not raw:
        raise UNAUTHORIZED
    return await _authenticate(raw)


async def require_admin(ctx: AuthContext = Depends(require_staff)) -> AuthContext:
    """Staff guard plus the ADMIN role."""
    if ctx.role is not UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This action requires a restaurant admin",
        )
    return ctx


async def require_superadmin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> SuperadminContext:
    """Platform-operator guard.

    A valid tenant token is explicitly **forbidden** (403) rather than merely
    unauthenticated: it is a real credential used on the wrong surface, and
    that distinction is useful in logs and to the caller.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UNAUTHORIZED

    try:
        claims = decode_access_token(credentials.credentials)
    except TokenError as exc:
        raise UNAUTHORIZED from exc

    if claims.get("scope") != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint requires a platform superadmin token",
        )

    try:
        admin_id = uuid.UUID(str(claims["sub"]))
    except (KeyError, ValueError) as exc:
        raise UNAUTHORIZED from exc

    try:
        token_version = int(claims.get("ver", 0))
    except (TypeError, ValueError) as exc:
        raise UNAUTHORIZED from exc

    async with SessionLocal() as session:
        admin = await session.get(PlatformAdmin, admin_id)
    if (
        admin is None
        or not admin.is_active
        or token_version != admin.token_version
    ):
        raise UNAUTHORIZED

    return SuperadminContext(admin=admin)


def assert_same_tenant(ctx: AuthContext, restaurant: Restaurant) -> None:
    """Staff endpoints addressed by slug must match the token's tenant."""
    if ctx.restaurant_id != restaurant.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token does not belong to this restaurant",
        )


# ---------------------------------------------------------------------------
# SaaS subscription state
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class SubscriptionState:
    """The result of evaluating one restaurant's current term."""

    restaurant_id: uuid.UUID
    subscription: SaasSubscription | None
    plan: SubscriptionPlan | None
    state: SubscriptionStatus
    starts_at: datetime | None
    ends_at: datetime | None
    grace_ends_at: datetime | None
    manual_cutoff: bool

    @property
    def is_active(self) -> bool:
        return self.state is SubscriptionStatus.ACTIVE

    @property
    def in_grace(self) -> bool:
        return self.state is SubscriptionStatus.GRACE_PERIOD

    @property
    def is_expired(self) -> bool:
        return self.state is SubscriptionStatus.EXPIRED


async def load_subscription_state(
    session: AsyncSession, restaurant_id: uuid.UUID
) -> SubscriptionState:
    """Load the single current term and evaluate it against the clock."""
    subscription = await session.scalar(
        select(SaasSubscription).where(
            SaasSubscription.restaurant_id == restaurant_id
        )
    )
    return SubscriptionState(
        restaurant_id=restaurant_id,
        subscription=subscription,
        plan=subscription.plan if subscription is not None else None,
        state=evaluate_state(subscription),
        starts_at=subscription.starts_at if subscription is not None else None,
        ends_at=subscription.ends_at if subscription is not None else None,
        grace_ends_at=(
            subscription.grace_ends_at if subscription is not None else None
        ),
        manual_cutoff=(
            subscription.manual_cutoff if subscription is not None else False
        ),
    )


def subscription_http_error(state: SubscriptionState) -> HTTPException:
    """403 with a machine-readable code the diner/staff UI can branch on."""
    if state.in_grace:
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "SUBSCRIPTION_GRACE_PERIOD",
                "message": (
                    "This restaurant's subscription is in its grace period. "
                    "New orders are paused while the owner renews."
                ),
            },
        )
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "code": "SUBSCRIPTION_EXPIRED",
            "message": "Service Temporarily Unavailable",
        },
    )


def assert_customer_menu_visible(state: SubscriptionState) -> None:
    """Grace keeps the menu visible (bills are still being settled); expiry does not."""
    if state.is_expired:
        raise subscription_http_error(state)


def assert_customer_can_order(state: SubscriptionState) -> None:
    """No *new* orders once the paid term ends, even during grace."""
    if not state.is_active:
        raise subscription_http_error(state)


def assert_active_subscription(state: SubscriptionState) -> None:
    """Block a write (menu edit, new table, QR generation, staff management)."""
    if not state.is_active:
        raise subscription_http_error(state)


def _restaurant_id_from_credentials(
    request: Request, credentials: HTTPAuthorizationCredentials | None
) -> uuid.UUID | None:
    """Best-effort tenant id for the router-wide write guards.

    A missing/invalid token is ignored here and left to the route's own auth
    dependency, so the guard never changes a 401 into a 403.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        claims = decode_access_token(credentials.credentials)
    except TokenError:
        return None
    if claims.get("scope") != "staff":
        return None
    try:
        return uuid.UUID(str(claims["restaurant_id"]))
    except (KeyError, ValueError):
        return None


async def require_active_tenant_mutation(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Router-level guard: only mutations, and only while fully paid.

    Attached to the menu/table/staff/admin routers, so a GET (analytics, VAT
    export, staff list) always passes. Grace is read + settle only.
    """
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    restaurant_id = _restaurant_id_from_credentials(request, credentials)
    if restaurant_id is None:
        return
    state = await load_subscription_state(session, restaurant_id)
    if not state.is_active:
        raise subscription_http_error(state)


async def require_unexpired_tenant_mutation(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> None:
    """Block writes only after the grace period has also ended.

    Used for the kitchen's status transitions and other work on already-open
    sessions, which must continue through grace.
    """
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    restaurant_id = _restaurant_id_from_credentials(request, credentials)
    if restaurant_id is None:
        return
    state = await load_subscription_state(session, restaurant_id)
    if state.is_expired:
        raise subscription_http_error(state)
