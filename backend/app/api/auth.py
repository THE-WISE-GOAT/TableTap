"""Staff authentication.

One login endpoint: email + password, optionally qualified by restaurant slug
because the same email may work at two outlets. The token carries ``sub``,
``restaurant_id``, ``role`` and ``scope=staff``; guards re-validate all of them
against the database on every request.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, require_staff
from app.core.security import create_access_token, verify_password
from app.db import get_session
from app.models import Restaurant, User
from app.schemas import RestaurantOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Shape check only: email_validator rejects reserved demo domains such as
    # ``*.test``, and login is a plain database lookup by normalised email.
    email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: str = Field(min_length=1, max_length=128)
    restaurant_slug: str | None = Field(
        default=None,
        max_length=80,
        description="Needed only when the same email exists at several restaurants",
    )


class StaffUserOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    role: str


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: StaffUserOut
    restaurant: RestaurantOut


def _user_out(user: User) -> StaffUserOut:
    return StaffUserOut(
        id=user.id, full_name=user.full_name, email=user.email, role=user.role.value
    )


@router.post("/login", response_model=LoginOut)
async def login(
    payload: LoginIn, session: AsyncSession = Depends(get_session)
) -> LoginOut:
    statement = (
        select(User)
        .join(Restaurant, User.restaurant_id == Restaurant.id)
        .where(
            func.lower(User.email) == payload.email.lower().strip(),
            User.is_active.is_(True),
            Restaurant.is_active.is_(True),
        )
        .options(selectinload(User.restaurant))
    )
    if payload.restaurant_slug:
        statement = statement.where(
            Restaurant.slug == payload.restaurant_slug.lower().strip()
        )

    users = (await session.scalars(statement)).all()
    if not users:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if len(users) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email is used by several restaurants; include restaurant_slug",
        )

    user = users[0]
    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token, expires_in = create_access_token(
        user_id=user.id, restaurant_id=user.restaurant_id, role=user.role
    )
    return LoginOut(
        access_token=token,
        expires_in=expires_in,
        user=_user_out(user),
        restaurant=RestaurantOut.model_validate(user.restaurant),
    )


@router.get("/me", response_model=StaffUserOut)
async def me(ctx: AuthContext = Depends(require_staff)) -> StaffUserOut:
    """Confirm which staff member and tenant the bearer token resolves to."""
    return _user_out(ctx.user)
