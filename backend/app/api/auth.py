"""Staff authentication and the signed-in user's own profile.

One login endpoint: email + password. A staff email is globally unique and
belongs to exactly one restaurant (``uq_users_email``), so sign-in needs no
tenant selector. ``restaurant_slug`` is still accepted from older clients but
only narrows the lookup; a mismatch fails like any other bad credential. The
token carries ``sub``, ``restaurant_id``, ``role`` and ``scope=staff``; guards
re-validate all of them against the database on every request.

Profile routes only ever touch ``ctx.user``: a cook cannot edit another cook,
and a display name or picture cannot change a role or a tenant.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, require_staff
from app.api.upload_utils import save_avatar
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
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
        description="Optional compatibility field; an email belongs to one restaurant",
    )


class StaffUserOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    role: str
    avatar_url: str | None = None


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: StaffUserOut
    restaurant: RestaurantOut


class ProfileNameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=120)

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Enter a display name")
        return name


class PasswordChangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class MessageOut(BaseModel):
    message: str


class PasswordChangeOut(MessageOut):
    """A password change also ends every other session, so it re-issues ours."""

    access_token: str
    expires_in: int


def _user_out(user: User) -> StaffUserOut:
    return StaffUserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role.value,
        avatar_url=user.avatar_url,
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

    user = await session.scalar(statement)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token, expires_in = create_access_token(
        user_id=user.id,
        restaurant_id=user.restaurant_id,
        role=user.role,
        token_version=user.token_version,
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


@router.patch("/me", response_model=StaffUserOut)
async def update_my_name(
    payload: ProfileNameIn,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> StaffUserOut:
    user = await session.get(User, ctx.user.id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    user.full_name = payload.full_name
    await session.commit()
    await session.refresh(user)
    return _user_out(user)


@router.post("/me/password", response_model=PasswordChangeOut)
async def change_my_password(
    payload: PasswordChangeIn,
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> PasswordChangeOut:
    user = await session.get(User, ctx.user.id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The current password is incorrect",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Choose a password that is different from the current one",
        )
    # Bump before commit so every token minted with the old password is
    # rejected on its next request (including this tab's current token).
    version = user.token_version + 1
    user.hashed_password = hash_password(payload.new_password)
    user.token_version = version
    await session.commit()

    token, expires_in = create_access_token(
        user_id=ctx.user.id,
        restaurant_id=ctx.restaurant_id,
        role=ctx.role,
        token_version=version,
    )
    return PasswordChangeOut(
        message="Password changed. Other devices must sign in again.",
        access_token=token,
        expires_in=expires_in,
    )


@router.post("/me/avatar", response_model=StaffUserOut)
async def upload_my_avatar(
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_staff),
    session: AsyncSession = Depends(get_session),
) -> StaffUserOut:
    """Store a 256 px WebP under the persistent uploads volume."""
    url = await save_avatar(file=file, owner_id=ctx.user.id)

    user = await session.get(User, ctx.user.id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    user.avatar_url = url
    await session.commit()
    await session.refresh(user)
    return _user_out(user)
