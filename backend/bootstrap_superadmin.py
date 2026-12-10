"""Create the platform Superadmin without seeding demo tenants.

The production entrypoint runs this once when ``BOOTSTRAP_SUPERADMIN=true``.
It is idempotent: an existing email is left untouched, including its password.
Reads ``SUPERADMIN_EMAIL`` / ``SUPERADMIN_PASSWORD`` / ``SUPERADMIN_NAME`` from
the environment (or the current ``.env``). Do not use ``seed.py`` in production:
it creates demo restaurants.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import func, select

from app.core.config import settings
from app.core.security import hash_password
from app.core.subscriptions import ensure_plans
from app.db import SessionLocal
from app.models import PlatformAdmin


async def bootstrap() -> None:
    email = settings.superadmin_email.strip().lower()
    if not email or not settings.superadmin_password:
        raise SystemExit(
            "SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD must be set to bootstrap"
        )
    if settings.superadmin_password == "SuperAdmin@123":
        raise SystemExit(
            "Refusing to create the platform admin with the public demo password. "
            "Set SUPERADMIN_PASSWORD to a unique value."
        )

    async with SessionLocal() as session:
        await ensure_plans(session)
        existing = await session.scalar(
            select(PlatformAdmin).where(func.lower(PlatformAdmin.email) == email)
        )
        if existing is not None:
            print(f"Superadmin {email} already exists; nothing to do.")
            await session.commit()
            return

        session.add(
            PlatformAdmin(
                email=email,
                full_name=settings.superadmin_name.strip() or "TableTap Superadmin",
                password_hash=hash_password(settings.superadmin_password),
                is_active=True,
            )
        )
        await session.commit()
        print(f"Created platform Superadmin {email}.")


if __name__ == "__main__":
    asyncio.run(bootstrap())
