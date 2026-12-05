"""Shared request dependencies: tenant resolution and role guards."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenError, decode_access_token
from app.db import SessionLocal
from app.models import Restaurant, User, UserRole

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

    async with SessionLocal() as session:
        user = await session.get(User, user_id)
    if (
        user is None
        or not user.is_active
        or user.restaurant_id != restaurant_id
        or claims.get("role") != user.role.value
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


def assert_same_tenant(ctx: AuthContext, restaurant: Restaurant) -> None:
    """Staff endpoints addressed by slug must match the token's tenant."""
    if ctx.restaurant_id != restaurant.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token does not belong to this restaurant",
        )
