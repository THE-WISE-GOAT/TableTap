"""Development seed for TableTap.

Run from ``/backend``:      python seed.py
Inside Docker Compose:      docker compose exec backend python seed.py

Seeds the SaaS catalog and three tenants, one per starter template:

1. **Himalayan Thakali Ghar** (``himalayan-spice``) — Thakali Kitchen, 3-month
   subscription, 25 historical orders kept from earlier demos.
2. **Lumbini Bakehouse & Cafe** (``lumbini-khaja-ghar``) — Cafe & Bakery,
   6-month subscription.
3. **SuperRestro Burger Co.** (``superrestro``) — Fast Food, 1-year
   subscription, used by the Superadmin's "View as Admin" button.

Each tenant gets 100 catalog items, 10 dine-in tables plus a ``TA`` takeaway
counter, and an admin and a staff login. Photos come from
``frontend/public/assets/menu`` (48+ WebP files, about 1 MB total).

Plus the platform Superadmin from ``SUPERADMIN_EMAIL`` / ``SUPERADMIN_PASSWORD``
/ ``SUPERADMIN_NAME``.

The seed is idempotent: rerunning it reuses the restaurant, users, tables,
tokens, subscription and ledger, updates branding and demo account details, and
reconciles the menu to the catalog (adds, updates, removes) so it stays exactly
100 items. Existing orders keep their frozen ``item_snapshot``. Development
only — never run it against production data.
"""

from __future__ import annotations

import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.core.starter_templates import get_template
from app.core.subscriptions import (
    ensure_plans,
    evaluate_state,
    grace_period_end,
    sync_status,
)
from app.db import SessionLocal
from app.models import (
    MenuItem,
    PlatformAdmin,
    Restaurant,
    RestaurantTable,
    SaasPayment,
    SaasPaymentMethod,
    SaasPaymentStatus,
    SaasSubscription,
    SubscriptionPlan,
    User,
    UserRole,
)
from app.services.provisioning import (
    provision_starter_pack,
    sync_template_menu,
)

DEMO_SLUG = "himalayan-spice"
ADMIN_EMAIL = "admin@himalayanspice.test"
STAFF_EMAIL = "staff@himalayanspice.test"
ADMIN_PASSWORD = "Admin@123"
STAFF_PASSWORD = "Staff@123"

LUMBINI_SLUG = "lumbini-khaja-ghar"
LUMBINI_ADMIN_EMAIL = "admin@lumbinikhajaghar.test"
LUMBINI_STAFF_EMAIL = "staff@lumbinikhajaghar.test"
LUMBINI_ADMIN_PASSWORD = "Lumbini@123"
LUMBINI_STAFF_PASSWORD = "LumbiniStaff@123"

SANDBOX_SLUG = "superrestro"
SANDBOX_ADMIN_EMAIL = "admin@superrestro.test"
SANDBOX_STAFF_EMAIL = "staff@superrestro.test"
SANDBOX_ADMIN_PASSWORD = "SuperRestro@123"
SANDBOX_STAFF_PASSWORD = "SandboxStaff@123"

TENANTS: list[dict[str, Any]] = [
    {
        "slug": DEMO_SLUG,
        "name": "Himalayan Thakali Ghar",
        "template": "thakali-kitchen",
        "address": "Lazimpat Road, Kathmandu 44600",
        "phone": "+977-1-4422334",
        "vat": "13.00",
        "admin": ("Anup Guragain", ADMIN_EMAIL, ADMIN_PASSWORD),
        "staff": [("Puja Tamang", STAFF_EMAIL, STAFF_PASSWORD)],
        "plan_code": "3M",
        "started_days_ago": 10,
        "payment": (
            SaasPaymentMethod.BANK_TRANSFER,
            "HS-3M-2082-0001",
            "3-month plan, Nabil Bank transfer",
        ),
    },
    {
        "slug": LUMBINI_SLUG,
        "name": "Lumbini Bakehouse & Cafe",
        "template": "cafe-bakery",
        "address": "Lumbini Sanskritik-8, Rupandehi",
        "phone": "+977-71-580112",
        "vat": "13.00",
        "admin": ("Bishnu Tharu", LUMBINI_ADMIN_EMAIL, LUMBINI_ADMIN_PASSWORD),
        "staff": [("Sita Pun", LUMBINI_STAFF_EMAIL, LUMBINI_STAFF_PASSWORD)],
        "plan_code": "6M",
        "started_days_ago": 30,
        "payment": (
            SaasPaymentMethod.ESEWA_QR,
            "LKG-6M-2082-0001",
            "6-month plan, eSewa QR settlement",
        ),
    },
    {
        "slug": SANDBOX_SLUG,
        "name": "SuperRestro Burger Co.",
        "template": "fast-food",
        "address": "Sandbox tenant — not a real restaurant",
        "phone": None,
        "vat": "13.00",
        "admin": (
            "Sandbox Admin",
            SANDBOX_ADMIN_EMAIL,
            SANDBOX_ADMIN_PASSWORD,
        ),
        "staff": [("Sandbox Staff", SANDBOX_STAFF_EMAIL, SANDBOX_STAFF_PASSWORD)],
        "plan_code": "1Y",
        "started_days_ago": 0,
        "payment": (
            SaasPaymentMethod.CASH,
            "SANDBOX-1Y-0001",
            "Sandbox tenant — no real money changed hands",
        ),
    },
]


# ---------------------------------------------------------------------------
# Idempotent helpers
# ---------------------------------------------------------------------------
async def _ensure_superadmin(session: AsyncSession) -> tuple[PlatformAdmin, bool]:
    admin = await session.scalar(
        select(PlatformAdmin).where(
            func.lower(PlatformAdmin.email) == settings.superadmin_email.lower()
        )
    )
    if admin is not None:
        return admin, False
    admin = PlatformAdmin(
        email=settings.superadmin_email.strip().lower(),
        full_name=settings.superadmin_name.strip(),
        password_hash=hash_password(settings.superadmin_password),
        is_active=True,
    )
    session.add(admin)
    await session.flush()
    return admin, True


async def _ensure_restaurant(
    session: AsyncSession, spec: dict[str, Any]
) -> tuple[Restaurant, bool]:
    restaurant = await session.scalar(
        select(Restaurant).where(Restaurant.slug == spec["slug"])
    )
    created = restaurant is None
    if restaurant is None:
        restaurant = Restaurant(
            slug=spec["slug"],
            esewa_product_code="EPAYTEST",
            esewa_secret_key=None,
            khalti_secret_key=None,
        )
        session.add(restaurant)

    # Demo identity: keep the slug and logins, refresh the display data.
    restaurant.name = spec["name"]
    restaurant.address = spec["address"]
    restaurant.phone = spec["phone"]
    template = get_template(spec["template"])
    assert template is not None
    restaurant.currency = "NPR"
    restaurant.vat_percent = Decimal(spec["vat"])
    restaurant.service_charge_percent = Decimal(template.service_charge_percent)
    restaurant.is_active = True
    await session.flush()
    return restaurant, created


async def _ensure_user(
    session: AsyncSession,
    restaurant: Restaurant,
    full_name: str,
    email: str,
    password: str,
    role: UserRole,
) -> tuple[User, bool]:
    user = await session.scalar(
        select(User).where(func.lower(User.email) == email.lower())
    )
    if user is not None:
        return user, False
    user = User(
        restaurant_id=restaurant.id,
        full_name=full_name,
        email=email.strip().lower(),
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    return user, True


async def _label_demo_tables(
    session: AsyncSession, restaurant: Restaurant
) -> list[RestaurantTable]:
    tables = (
        await session.scalars(
            select(RestaurantTable)
            .where(RestaurantTable.restaurant_id == restaurant.id)
            .order_by(RestaurantTable.is_takeaway, RestaurantTable.table_number)
        )
    ).all()
    for table in tables:
        if table.is_takeaway:
            table.label = "Takeaway counter"
        else:
            table.label = f"Table {int(table.table_number)}"
    await session.flush()
    return list(tables)


async def _ensure_subscription(
    session: AsyncSession,
    restaurant: Restaurant,
    plan: SubscriptionPlan,
    spec: dict[str, Any],
) -> SaasSubscription:
    subscription = await session.scalar(
        select(SaasSubscription).where(
            SaasSubscription.restaurant_id == restaurant.id
        )
    )
    if subscription is not None:
        return subscription

    now = datetime.now(UTC)
    starts = now - timedelta(days=spec["started_days_ago"])
    ends = starts + timedelta(days=plan.duration_days)
    subscription = SaasSubscription(
        restaurant=restaurant,
        plan=plan,
        starts_at=starts,
        ends_at=ends,
        grace_ends_at=grace_period_end(ends),
        manual_cutoff=False,
    )
    sync_status(subscription, now=now)
    session.add(subscription)
    await session.flush()
    return subscription


async def _ensure_payment(
    session: AsyncSession,
    restaurant: Restaurant,
    subscription: SaasSubscription,
    plan: SubscriptionPlan,
    spec: dict[str, Any],
    reviewer: PlatformAdmin,
) -> bool:
    method, reference, note = spec["payment"]
    existing = await session.scalar(
        select(SaasPayment.id).where(
            SaasPayment.restaurant_id == restaurant.id,
            SaasPayment.reference_code == reference,
        )
    )
    if existing is not None:
        return False

    session.add(
        SaasPayment(
            restaurant_id=restaurant.id,
            subscription_id=subscription.id,
            plan=plan,
            amount_npr=plan.price_npr,
            payment_method=method,
            reference_code=reference,
            proof_image_url=None,
            status=SaasPaymentStatus.APPROVED,
            notes=note,
            reviewed_by=reviewer.id,
            reviewed_at=datetime.now(UTC),
        )
    )
    return True


async def seed() -> None:
    reports: list[dict[str, Any]] = []

    async with SessionLocal() as session:
        plans = await ensure_plans(session)
        superadmin, superadmin_created = await _ensure_superadmin(session)
        await session.flush()

        for spec in TENANTS:
            restaurant, restaurant_created = await _ensure_restaurant(session, spec)
            admin_name, admin_email, admin_password = spec["admin"]
            admin, admin_created = await _ensure_user(
                session,
                restaurant,
                admin_name,
                admin_email,
                admin_password,
                UserRole.ADMIN,
            )
            staff_rows: list[tuple[str, str, str, bool]] = []
            for staff_name, staff_email, staff_password in spec["staff"]:
                _, created = await _ensure_user(
                    session,
                    restaurant,
                    staff_name,
                    staff_email,
                    staff_password,
                    UserRole.STAFF,
                )
                staff_rows.append((staff_name, staff_email, staff_password, created))

            # Branding + the 10 tables and takeaway counter (idempotent).
            await provision_starter_pack(session, restaurant, spec["template"])
            # Converge the menu to the 100-item catalog (updates and removals).
            await sync_template_menu(
                session, restaurant, spec["template"], replace=True
            )
            tables = await _label_demo_tables(session, restaurant)
            item_count = await session.scalar(
                select(func.count(MenuItem.id)).where(
                    MenuItem.restaurant_id == restaurant.id
                )
            )

            plan = plans[spec["plan_code"]]
            subscription = await _ensure_subscription(
                session, restaurant, plan, spec
            )
            payment_added = await _ensure_payment(
                session, restaurant, subscription, plan, spec, superadmin
            )

            await session.commit()

            reports.append(
                {
                    "restaurant": restaurant,
                    "created": restaurant_created,
                    "admin": (admin_name, admin_email, admin_password, admin_created),
                    "staff": staff_rows,
                    "tables": [
                        (table.table_number, table.label, table.qr_token)
                        for table in tables
                    ],
                    "item_count": item_count,
                    "plan": plan,
                    "subscription": subscription,
                    "payment_added": payment_added,
                }
            )

    base = settings.public_base_url.rstrip("/")
    api = settings.api_base_url.rstrip("/")
    print("TableTap seed complete\n")
    print("Platform Superadmin (separate identity — never a tenant user)")
    print(
        f"  Login     : {settings.superadmin_email} / {settings.superadmin_password}"
        + ("" if superadmin_created else "  (existing; password unchanged)")
    )
    print(f"  Console   : {base}/superadmin/login")
    print(f"  API login : POST {api}/api/superadmin/auth/login")
    print(f"  View demo : POST {api}/api/superadmin/demo-admin-token")

    for report in reports:
        restaurant: Restaurant = report["restaurant"]
        subscription: SaasSubscription = report["subscription"]
        plan: SubscriptionPlan = report["plan"]
        state = evaluate_state(subscription).value
        print(f"\n{restaurant.name}  ({restaurant.slug})")
        print(f"  Template    : {restaurant.starter_template}")
        if not report["created"]:
            print("  Note: tenant already existed; data was refreshed in place.")
        admin_name, admin_email, admin_password, admin_created = report["admin"]
        print(
            f"  Admin login : {admin_email} / {admin_password}"
            + ("" if admin_created else "  (existing; password unchanged)")
        )
        for staff_name, staff_email, staff_password, staff_created in report["staff"]:
            print(
                f"  Staff login : {staff_email} / {staff_password}"
                + ("" if staff_created else "  (existing; password unchanged)")
            )
        print(
            f"  Subscription: {plan.code} ({plan.name}, रू {plan.price_npr}) — "
            f"{state} until {subscription.ends_at:%Y-%m-%d %H:%M} UTC "
            f"(grace to {subscription.grace_ends_at:%Y-%m-%d %H:%M} UTC)"
        )
        print(
            f"  Seed ledger : "
            f"{'paid entry added' if report['payment_added'] else 'already recorded'}"
        )
        print(f"  Menu items  : {report['item_count']} (catalog is 100)")
        print(f"  Admin URL   : {base}/admin/{restaurant.slug}")
        print(f"  Staff URL   : {base}/staff/{restaurant.slug}")
        print("  QR / ordering URLs (the ?k= token is what authorises the table):")
        for number, label, token in report["tables"]:
            if number == "TA":
                print(f"    {'Takeaway':<18} {base}/r/{restaurant.slug}/takeaway")
            else:
                print(
                    f"    {(label or number):<18} "
                    f"{base}/r/{restaurant.slug}/t/{number}?k={token}"
                )

    print(f"\nAPI docs: {api}/docs")


if __name__ == "__main__":
    asyncio.run(seed())
