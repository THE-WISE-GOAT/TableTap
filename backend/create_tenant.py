"""Create a restaurant and its first owner account.

This is the production bootstrap: the demo seed must never run against real
data, but a new deployment still needs one tenant and one ADMIN login.

Run from ``/backend``::

    python create_tenant.py --name "Himalayan Spice" --slug himalayan-spice \
        --admin-email owner@example.com --admin-password 'a long passphrase'

Inside Docker Compose::

    docker compose exec backend python create_tenant.py ...

The command is intentionally not idempotent for a *new* slug: if the slug
already exists it exits non-zero without changing anything, so a retry cannot
silently reset a password.

The owner email is global: one login belongs to exactly one restaurant, so a
second bootstrap with the same address is refused rather than creating an
ambiguous identity.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select

from app.core.config import settings
from app.core.money import quantize_npr
from app.core.security import hash_password
from app.core.starter_templates import STARTER_TEMPLATES
from app.core.subscriptions import ensure_plans, new_period, sync_status
from app.db import SessionLocal, engine
from app.models import Restaurant, SaasSubscription, User, UserRole
from app.services.provisioning import provision_starter_pack

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MIN_PASSWORD_LENGTH = 10


def _percent(value: str, label: str) -> Decimal:
    try:
        percent = quantize_npr(Decimal(value))
    except (InvalidOperation, ValueError):
        raise SystemExit(f"{label} must be a number")
    if percent < 0 or percent > 100:
        raise SystemExit(f"{label} must be between 0 and 100")
    return percent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="restaurant display name")
    parser.add_argument("--slug", required=True, help="lowercase URL slug, e.g. himalayan-spice")
    parser.add_argument("--admin-email", required=True, help="owner login email")
    parser.add_argument(
        "--admin-password",
        required=True,
        help="owner password (10+ characters; quote it in the shell)",
    )
    parser.add_argument("--admin-name", default="Owner", help="owner display name")
    parser.add_argument("--address", default=None)
    parser.add_argument("--phone", default=None)
    parser.add_argument(
        "--vat", default=None, help="VAT percent (default 13, or the template's)"
    )
    parser.add_argument(
        "--service-charge",
        default=None,
        help="service charge percent (default 0, or the template's)",
    )
    parser.add_argument(
        "--template",
        default=None,
        choices=[template.code for template in STARTER_TEMPLATES],
        help="starter pack: tables, menu, add-ons and branding",
    )
    parser.add_argument(
        "--plan-code",
        default="1M",
        choices=["1M", "3M", "6M", "1Y"],
        help="initial SaaS plan (default 1M)",
    )
    return parser.parse_args()


async def create(args: argparse.Namespace) -> int:
    slug = args.slug.strip().lower()
    email = args.admin_email.strip().lower()
    name = args.name.strip()
    password = args.admin_password

    if not name:
        raise SystemExit("--name cannot be empty")
    if not SLUG_PATTERN.match(slug):
        raise SystemExit("--slug must be lowercase letters, digits and single hyphens")
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise SystemExit("--admin-email is not a valid email address")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise SystemExit(f"--admin-password must be at least {MIN_PASSWORD_LENGTH} characters")

    vat = _percent(args.vat, "--vat") if args.vat is not None else None
    service = (
        _percent(args.service_charge, "--service-charge")
        if args.service_charge is not None
        else None
    )

    async with SessionLocal() as session:
        if await session.scalar(select(Restaurant.id).where(Restaurant.slug == slug)):
            print(f"Restaurant slug '{slug}' already exists; nothing changed.", file=sys.stderr)
            return 1
        # Email is globally unique: a second restaurant may not reuse the same
        # login. The slug check above remains the duplicate-tenant guard.
        if await session.scalar(
            select(User.id).where(func.lower(User.email) == email)
        ):
            print(
                f"Email '{email}' already belongs to a restaurant; nothing changed.",
                file=sys.stderr,
            )
            return 1

        restaurant = Restaurant(
            name=name,
            slug=slug,
            address=args.address,
            phone=args.phone,
            is_active=True,
            **({"vat_percent": vat} if vat is not None else {}),
            **({"service_charge_percent": service} if service is not None else {}),
        )
        session.add(restaurant)
        await session.flush()

        summary = await provision_starter_pack(
            session, restaurant, getattr(args, "template", None)
        )
        # An explicit CLI value beats the template default.
        if vat is not None:
            restaurant.vat_percent = vat
        if service is not None:
            restaurant.service_charge_percent = service

        owner = User(
            restaurant_id=restaurant.id,
            full_name=args.admin_name.strip() or "Owner",
            email=email,
            hashed_password=hash_password(password),
            role=UserRole.ADMIN,
            is_active=True,
        )
        session.add(owner)

        plans = await ensure_plans(session)
        plan_code = getattr(args, "plan_code", "1M")
        plan = plans[plan_code]
        starts, ends, grace = new_period(duration_days=plan.duration_days)
        subscription = SaasSubscription(
            restaurant=restaurant,
            plan=plan,
            starts_at=starts,
            ends_at=ends,
            grace_ends_at=grace,
            manual_cutoff=False,
        )
        sync_status(subscription)
        session.add(subscription)
        await session.commit()

        base = settings.public_base_url.rstrip("/")
        print(f"Created '{restaurant.name}' ({restaurant.slug})")
        print(f"Owner: {owner.email}  role=ADMIN  id={owner.id}")
        print(
            f"Plan:  {plan.code} ({plan.name}, NPR {plan.price_npr}) "
            f"until {subscription.ends_at:%Y-%m-%d}"
        )
        if summary is not None:
            print(
                f"Pack:  {summary.template} — {summary.tables} tables/counter, "
                f"{summary.categories} categories, {summary.items} dishes, "
                f"{summary.groups} add-on groups"
            )
        else:
            print("Pack:  none (empty menu — add dishes in Admin → Menu)")
        print(f"Staff:  {base}/staff/{restaurant.slug}")
        print(f"Admin:  {base}/admin/{restaurant.slug}")
    return 0


async def main() -> int:
    args = parse_args()
    try:
        return await create(args)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
