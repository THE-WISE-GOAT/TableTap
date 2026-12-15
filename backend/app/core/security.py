"""Password hashing and JWT issuing/verification.

Tokens are short-lived HS256 JWTs. The tenant (``restaurant_id``) and the role
are signed into the token, and the API re-checks both against the database on
every request — a token minted before a role change stops working immediately.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.models import UserRole

ALGORITHM = "HS256"
PASSWORD_HASH = PasswordHash.recommended()


class TokenError(Exception):
    """Raised when a token is missing, malformed, expired or mis-scoped."""


def hash_password(password: str) -> str:
    return PASSWORD_HASH.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return PASSWORD_HASH.verify(plain_password, hashed_password)
    except Exception:  # malformed hash stored in the row
        return False


def create_access_token(
    *,
    user_id: uuid.UUID,
    restaurant_id: uuid.UUID,
    role: UserRole,
    token_version: int = 0,
    scope: str = "staff",
) -> tuple[str, int]:
    """Return ``(token, expires_in_seconds)``."""
    expires_in = settings.access_token_expire_minutes * 60
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "restaurant_id": str(restaurant_id),
        "role": role.value,
        "ver": token_version,
        "scope": scope,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM), expires_in


def create_superadmin_token(
    *, admin_id: uuid.UUID, email: str, token_version: int = 0
) -> tuple[str, int]:
    """A platform-operator token: ``scope=superadmin`` and no tenant claims.

    It carries no ``restaurant_id``/``role``, so the tenant guards cannot
    mistake it for staff, and ``require_superadmin`` refuses any staff token.
    """
    expires_in = settings.access_token_expire_minutes * 60
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(admin_id),
        "email": email,
        "ver": token_version,
        "scope": "superadmin",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM), expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode any TableTap token; each guard validates its own scope/claims."""
    try:
        return jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub", "scope"]},
        )
    except jwt.InvalidTokenError as exc:
        raise TokenError("Invalid or expired token") from exc
