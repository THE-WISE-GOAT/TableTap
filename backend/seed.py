"""Development seed for TableTap.

Run from ``/backend``:      python seed.py
Inside Docker Compose:      docker compose exec backend python seed.py

Seeds the SaaS catalog and three tenants:

1. **Himalayan Spice & Cafe** (``himalayan-spice``) — 3-month subscription.
2. **Lumbini Khaja Ghar** (``lumbini-khaja-ghar``) — 6-month subscription and
   an authentic Nepali khaja menu.
3. **SuperRestro Sandbox** (``superrestro``) — 1-year subscription, used only
   by the Superadmin's "View as Admin" button.

Plus the platform Superadmin from ``SUPERADMIN_EMAIL`` / ``SUPERADMIN_PASSWORD``
/ ``SUPERADMIN_NAME``.

The seed is idempotent per tenant: rerunning it reuses an existing restaurant,
admin, staff, tables, menu and subscription, and only fills in what is missing
(which is how an existing dev database picks up its subscription). Development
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
from app.core.subscriptions import (
    ensure_plans,
    evaluate_state,
    grace_period_end,
    sync_status,
)
from app.db import SessionLocal
from app.models import (
    MenuCategory,
    MenuItem,
    ModifierGroup,
    ModifierOption,
    PlatformAdmin,
    Restaurant,
    RestaurantTable,
    SaasPayment,
    SaasPaymentMethod,
    SaasPaymentStatus,
    SaasSubscription,
    SelectionType,
    SubscriptionPlan,
    User,
    UserRole,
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

# table_number, label
TABLES: list[tuple[str, str]] = [
    ("01", "Ground Floor 1"),
    ("02", "Ground Floor 2"),
    ("03", "Window 3"),
    ("04", "Rooftop 4"),
    ("05", "Rooftop 5"),
    ("06", "Garden 6"),
]

LUMBINI_TABLES: list[tuple[str, str]] = [
    ("01", "Front Hall 1"),
    ("02", "Front Hall 2"),
    ("03", "Courtyard 3"),
    ("04", "Family Corner 4"),
]

SANDBOX_TABLES: list[tuple[str, str]] = [
    ("01", "Sandbox Table 1"),
    ("02", "Sandbox Table 2"),
]

# name, selection_type, required, max_selections, [(option, price_delta_npr, is_default)]
MODIFIER_GROUPS: list[tuple[str, SelectionType, bool, int | None, list[tuple[str, str, bool]]]] = [
    (
        "Spice Level",
        SelectionType.SINGLE,
        True,
        None,
        [
            ("Mild", "0.00", True),
            ("Medium", "0.00", False),
            ("Hot", "0.00", False),
            ("Extra Hot", "0.00", False),
        ],
    ),
    (
        "Momo Add-ons",
        SelectionType.MULTI,
        False,
        3,
        [
            ("Extra Cheese", "80.00", False),
            ("Extra Achar", "40.00", False),
            ("No Onion", "0.00", False),
            ("Extra 2 Pieces", "90.00", False),
        ],
    ),
    (
        "Coffee Upgrades",
        SelectionType.MULTI,
        False,
        2,
        [
            ("Lactose-Free Oat Milk", "50.00", False),
            ("Extra Espresso Shot", "70.00", False),
            ("No Sugar", "0.00", False),
            ("Less Ice", "0.00", False),
        ],
    ),
    (
        "Porridge Add-ons",
        SelectionType.MULTI,
        False,
        2,
        [
            ("Extra Seeds", "40.00", False),
            ("No Added Sugar", "0.00", True),
            ("Extra Fruit", "60.00", False),
        ],
    ),
]

# (category, name_ne, sort_order, items)
# item keys: name, name_ne, description, description_ne, price, tags, allergens,
#            spice, groups
MENU: list[dict[str, Any]] = [
    {
        "category": "Momo & Dumplings",
        "name_ne": "मम र डम्पलिङ",
        "sort_order": 1,
        "items": [
            {
                "name": "Steam Chicken Momo",
                "name_ne": "स्टिम चिकन मम",
                "description": "Ten hand-pleated momos, house achar, sesame-tomato chutney",
                "description_ne": "दश वटा हातले बनाइएको मम, घरको अचार र तिल-गोलभेडाको चटनी",
                "price": "220.00",
                "tags": ["NUT_FREE"],
                "allergens": ["gluten", "sesame", "soy"],
                "spice": True,
                "groups": ["Spice Level", "Momo Add-ons"],
            },
            {
                "name": "Jhol Chicken Momo",
                "name_ne": "झोल चिकन मम",
                "description": "Momo swimming in a warm sesame-tomato jhol",
                "description_ne": "तातो तिल-गोलभेडाको झोलमा डुबाइएको मम",
                "price": "260.00",
                "tags": ["NUT_FREE"],
                "allergens": ["gluten", "sesame", "soy"],
                "spice": True,
                "groups": ["Spice Level", "Momo Add-ons"],
            },
            {
                "name": "Vegan Vegetable Momo",
                "name_ne": "भेगन तरकारी मम",
                "description": "Cabbage, carrot and spring onion, no dairy",
                "description_ne": "बन्दा, गाजर र हरियो प्याज, दुध नभएको",
                "price": "190.00",
                "tags": ["VEGAN", "VEGETARIAN", "LACTOSE_FREE", "NUT_FREE"],
                "allergens": ["gluten", "soy"],
                "spice": True,
                "groups": ["Spice Level", "Momo Add-ons"],
            },
        ],
    },
    {
        "category": "Thakali & Mains",
        "name_ne": "थकाली र मुख्य परिकार",
        "sort_order": 2,
        "items": [
            {
                "name": "Thakali Set",
                "name_ne": "थकाली सेट",
                "description": "Rice, black lentil dal, gundruk, seasonal tarkari, achar, papad",
                "description_ne": "भात, कालो दाल, गुन्द्रुक, मौसमी तरकारी, अचार र पापड",
                "price": "450.00",
                "tags": ["VEGETARIAN"],
                "allergens": ["mustard", "sesame"],
                "spice": True,
                "groups": ["Spice Level"],
            },
            {
                "name": "Chicken Sekuwa",
                "name_ne": "चिकन सेकुवा",
                "description": "Charcoal-grilled chicken, timur salt, beaten rice",
                "description_ne": "कोइलामा पोलेको कुखुरा, टिमुर नुन र चिउरा",
                "price": "380.00",
                "tags": ["GLUTEN_FREE", "LOW_SUGAR"],
                "allergens": ["mustard"],
                "spice": True,
                "groups": ["Spice Level"],
            },
            {
                "name": "Aloo Tama Bodi",
                "name_ne": "आलु टामा बोडी",
                "description": "Bamboo shoot, potato and black-eyed beans, slow cooked",
                "description_ne": "तामा, आलु र बोडी, बिस्तारै पकाइएको",
                "price": "260.00",
                "tags": ["VEGAN", "VEGETARIAN", "GLUTEN_FREE", "NUT_FREE"],
                "allergens": ["mustard"],
                "spice": True,
                "groups": ["Spice Level"],
            },
        ],
    },
    {
        "category": "Breakfast & Breads",
        "name_ne": "बिहानको खाना र रोटी",
        "sort_order": 3,
        "items": [
            {
                "name": "Sel Roti with Aloo Achar",
                "name_ne": "सेल रोटी र आलु अचार",
                "description": "Two crisp rice-flour rings, tangy potato pickle",
                "description_ne": "दुई वटा कुरकुरे चामलको सेल रोटी, अमिलो आलु अचार",
                "price": "120.00",
                "tags": ["VEGETARIAN", "GLUTEN_FREE"],
                "allergens": ["mustard"],
                "spice": False,
                "groups": [],
            },
            {
                "name": "Buckwheat Pancake",
                "name_ne": "फापर प्यानकेक",
                "description": "Nepali buckwheat, honey on the side, seasonal fruit",
                "description_ne": "नेपाली फापर, छेउमा मह र मौसमी फलफूल",
                "price": "250.00",
                "tags": ["GLUTEN_FREE", "VEGETARIAN", "LOW_SUGAR"],
                "allergens": ["egg", "milk"],
                "spice": False,
                "groups": [],
            },
        ],
    },
    {
        "category": "Cafe & Healthy",
        "name_ne": "क्याफे र स्वस्थ खाना",
        "sort_order": 4,
        "items": [
            {
                "name": "Sugar-Free Millet Porridge",
                "name_ne": "चिनी नभएको कोदोको दलिया",
                "description": "Foxtail millet, warm milk, seeds, no added sugar",
                "description_ne": "कोदो, तातो दुध र बीउ, चिनी नहालेको",
                "price": "280.00",
                "tags": [
                    "LOW_SUGAR",
                    "DIABETIC_FRIENDLY",
                    "GLUTEN_FREE",
                    "VEGETARIAN",
                    "NUT_FREE",
                ],
                "allergens": ["milk"],
                "spice": False,
                "groups": ["Porridge Add-ons"],
            },
            {
                "name": "Lactose-Free Oat Cold Coffee",
                "name_ne": "ल्याक्टोज-फ्री ओट कोल्ड कफी",
                "description": "Double shot, oat milk, lightly sweetened on request",
                "description_ne": "डबल सट, ओट दुध, चाहेमा हल्का गुलियो",
                "price": "240.00",
                "tags": ["LACTOSE_FREE", "VEGAN", "LOW_SUGAR"],
                "allergens": ["oats"],
                "spice": False,
                "groups": ["Coffee Upgrades"],
            },
            {
                "name": "Masala Tea",
                "name_ne": "मसला चिया",
                "description": "Cardamom, ginger, clove; milk or oat milk",
                "description_ne": "अलैंची, अदुवा र ल्वाङ; दुध वा ओट दुध",
                "price": "80.00",
                "tags": ["VEGETARIAN", "GLUTEN_FREE"],
                "allergens": ["milk"],
                "spice": False,
                "groups": ["Coffee Upgrades"],
            },
            {
                "name": "Fresh Lemon Soda",
                "name_ne": "ताजा लेमन सोडा",
                "description": "Hand-squeezed lemon, soda, no added sugar option",
                "description_ne": "हातले निचोरेको कागती, सोडा, चिनी नहालेको विकल्प",
                "price": "120.00",
                "tags": ["VEGAN", "GLUTEN_FREE", "LOW_SUGAR", "DIABETIC_FRIENDLY"],
                "allergens": [],
                "spice": False,
                "groups": [],
            },
        ],
    },
]

LUMBINI_MENU: list[dict[str, Any]] = [
    {
        "category": "Khaja & Snacks",
        "name_ne": "नेपाली खाजा",
        "sort_order": 1,
        "items": [
            {
                "name": "Chicken Mo:Mo",
                "name_ne": "कुखुराको मःमः",
                "description": "Ten steamed momos, sesame achar on the side",
                "description_ne": "दश वटा स्टिम मःमः, छेउमा तिलको अचार",
                "price": "220.00",
                "tags": ["NUT_FREE"],
                "allergens": ["gluten", "sesame", "soy"],
                "spice": False,
                "groups": [],
            },
            {
                "name": "Chicken Choila",
                "name_ne": "कुखुराको छोयला",
                "description": "Charred chicken tossed with timur, mustard oil and garlic",
                "description_ne": "आगोमा पोलेको कुखुरा, टिमुर, तोरीको तेल र लसुनसँग",
                "price": "280.00",
                "tags": ["GLUTEN_FREE", "NUT_FREE"],
                "allergens": ["mustard"],
                "spice": False,
                "groups": [],
            },
            {
                "name": "Bara",
                "name_ne": "बारा",
                "description": "Black lentil griddle cake, egg on request, aloo achar",
                "description_ne": "कालो दालको बारा, चाहेमा अण्डा, आलु अचार",
                "price": "180.00",
                "tags": ["VEGETARIAN", "GLUTEN_FREE"],
                "allergens": ["mustard"],
                "spice": False,
                "groups": [],
            },
            {
                "name": "Sel Roti",
                "name_ne": "सेल रोटी",
                "description": "Crisp rice-flour ring, served warm with aloo achar",
                "description_ne": "कुरकुरे चामलको सेल रोटी, तातो आलु अचारसँग",
                "price": "100.00",
                "tags": ["VEGETARIAN", "GLUTEN_FREE"],
                "allergens": ["mustard"],
                "spice": False,
                "groups": [],
            },
        ],
    },
    {
        "category": "Dal Bhat & Mains",
        "name_ne": "दाल भात र मुख्य परिकार",
        "sort_order": 2,
        "items": [
            {
                "name": "Dal Bhat Tarkari",
                "name_ne": "दाल भात तरकारी",
                "description": "Rice, lentil dal, seasonal tarkari, achar and papad",
                "description_ne": "भात, दाल, मौसमी तरकारी, अचार र पापड",
                "price": "350.00",
                "tags": ["VEGETARIAN", "NUT_FREE"],
                "allergens": ["mustard", "sesame"],
                "spice": False,
                "groups": [],
            },
        ],
    },
    {
        "category": "Chiya & Drinks",
        "name_ne": "चिया र पेय",
        "sort_order": 3,
        "items": [
            {
                "name": "Masala Chiya",
                "name_ne": "मसला चिया",
                "description": "Cardamom, ginger and clove brewed with milk",
                "description_ne": "अलैंची, अदुवा र ल्वाङ दुधसँग पकाइएको चिया",
                "price": "70.00",
                "tags": ["VEGETARIAN", "GLUTEN_FREE"],
                "allergens": ["milk"],
                "spice": False,
                "groups": [],
            },
        ],
    },
]

SANDBOX_MENU: list[dict[str, Any]] = [
    {
        "category": "Sandbox Menu",
        "name_ne": "स्यान्डबक्स मेनु",
        "sort_order": 1,
        "items": [
            {
                "name": "Demo Mo:Mo",
                "name_ne": "डेमो मःमः",
                "description": "Sandbox-only dish; safe to order, edit and delete",
                "description_ne": "स्यान्डबक्सको लागि मात्र; अर्डर, सम्पादन र मेटाउन सुरक्षित",
                "price": "200.00",
                "tags": ["VEGETARIAN"],
                "allergens": [],
                "spice": False,
                "groups": [],
            },
            {
                "name": "Demo Chiya",
                "name_ne": "डेमो चिया",
                "description": "Sandbox-only milk tea",
                "description_ne": "स्यान्डबक्सको लागि मात्र दुध चिया",
                "price": "60.00",
                "tags": ["VEGETARIAN"],
                "allergens": ["milk"],
                "spice": False,
                "groups": [],
            },
        ],
    },
]


TENANTS: list[dict[str, Any]] = [
    {
        "slug": DEMO_SLUG,
        "name": "Himalayan Spice & Cafe",
        "address": "Lazimpat Road, Kathmandu 44600",
        "phone": "+977-1-4422334",
        "vat": "13.00",
        "service": "10.00",
        "admin": ("Anup Guragain", ADMIN_EMAIL, ADMIN_PASSWORD),
        "staff": [("Puja Tamang", STAFF_EMAIL, STAFF_PASSWORD)],
        "tables": TABLES,
        "groups": MODIFIER_GROUPS,
        "menu": MENU,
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
        "name": "Lumbini Khaja Ghar",
        "address": "Lumbini Sanskritik-8, Rupandehi",
        "phone": "+977-71-580112",
        "vat": "13.00",
        "service": "0.00",
        "admin": ("Bishnu Tharu", LUMBINI_ADMIN_EMAIL, LUMBINI_ADMIN_PASSWORD),
        "staff": [("Sita Pun", LUMBINI_STAFF_EMAIL, LUMBINI_STAFF_PASSWORD)],
        "tables": LUMBINI_TABLES,
        "groups": [],
        "menu": LUMBINI_MENU,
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
        "name": "SuperRestro Sandbox",
        "address": "Sandbox tenant — not a real restaurant",
        "phone": None,
        "vat": "13.00",
        "service": "0.00",
        "admin": (
            "Sandbox Admin",
            SANDBOX_ADMIN_EMAIL,
            SANDBOX_ADMIN_PASSWORD,
        ),
        "staff": [("Sandbox Staff", SANDBOX_STAFF_EMAIL, SANDBOX_STAFF_PASSWORD)],
        "tables": SANDBOX_TABLES,
        "groups": [],
        "menu": SANDBOX_MENU,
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
    if restaurant is not None:
        return restaurant, False
    restaurant = Restaurant(
        name=spec["name"],
        slug=spec["slug"],
        address=spec["address"],
        phone=spec["phone"],
        currency="NPR",
        vat_percent=Decimal(spec["vat"]),
        service_charge_percent=Decimal(spec["service"]),
        esewa_product_code="EPAYTEST",
        esewa_secret_key=None,
        khalti_secret_key=None,
        is_active=True,
    )
    session.add(restaurant)
    await session.flush()
    return restaurant, True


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


async def _ensure_tables(
    session: AsyncSession, restaurant: Restaurant, specs: list[tuple[str, str]]
) -> list[RestaurantTable]:
    existing = {
        table.table_number: table
        for table in (
            await session.scalars(
                select(RestaurantTable).where(
                    RestaurantTable.restaurant_id == restaurant.id
                )
            )
        ).all()
    }
    tables: list[RestaurantTable] = []
    for number, label in specs:
        table = existing.get(number)
        if table is None:
            table = RestaurantTable(
                restaurant_id=restaurant.id,
                table_number=number,
                label=label,
                qr_token=secrets.token_urlsafe(24),
            )
            session.add(table)
            existing[number] = table
        tables.append(table)
    await session.flush()
    return tables


async def _ensure_menu(
    session: AsyncSession,
    restaurant: Restaurant,
    group_specs: list[
        tuple[str, SelectionType, bool, int | None, list[tuple[str, str, bool]]]
    ],
    menu_specs: list[dict[str, Any]],
) -> int:
    """Create the menu only for a tenant that has none yet."""
    existing_category = await session.scalar(
        select(MenuCategory.id)
        .where(MenuCategory.restaurant_id == restaurant.id)
        .limit(1)
    )
    if existing_category is not None:
        return 0

    groups: dict[str, ModifierGroup] = {}
    for group_name, selection_type, required, max_selections, options in group_specs:
        group = ModifierGroup(
            restaurant_id=restaurant.id,
            name=group_name,
            selection_type=selection_type,
            is_required=required,
            max_selections=max_selections,
            sort_order=len(groups),
        )
        group.options = [
            ModifierOption(
                restaurant_id=restaurant.id,
                name=option_name,
                price_delta_npr=Decimal(price_delta),
                is_default=is_default,
                sort_order=position,
            )
            for position, (option_name, price_delta, is_default) in enumerate(options)
        ]
        session.add(group)
        groups[group_name] = group
    await session.flush()

    item_count = 0
    for category_payload in menu_specs:
        category = MenuCategory(
            restaurant_id=restaurant.id,
            name=category_payload["category"],
            name_ne=category_payload["name_ne"],
            sort_order=category_payload["sort_order"],
        )
        session.add(category)
        await session.flush()

        for item_payload in category_payload["items"]:
            session.add(
                MenuItem(
                    restaurant_id=restaurant.id,
                    category_id=category.id,
                    name=item_payload["name"],
                    name_ne=item_payload["name_ne"],
                    description=item_payload["description"],
                    description_ne=item_payload["description_ne"],
                    base_price_npr=Decimal(item_payload["price"]),
                    is_available=True,
                    dietary_tags=item_payload["tags"],
                    allergen_warnings=item_payload["allergens"],
                    spice_customizable=item_payload["spice"],
                    modifier_groups=[
                        groups[group_name] for group_name in item_payload["groups"]
                    ],
                )
            )
            item_count += 1
    return item_count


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
                staff_rows.append(
                    (staff_name, staff_email, staff_password, created)
                )

            tables = await _ensure_tables(session, restaurant, spec["tables"])
            item_count = await _ensure_menu(
                session, restaurant, spec["groups"], spec["menu"]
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
    print(f"  API login : POST {api}/api/superadmin/auth/login")
    print(f"  View demo : POST {api}/api/superadmin/demo-admin-token")

    for report in reports:
        restaurant: Restaurant = report["restaurant"]
        subscription: SaasSubscription = report["subscription"]
        plan: SubscriptionPlan = report["plan"]
        state = evaluate_state(subscription).value
        print(f"\n{restaurant.name}  ({restaurant.slug})")
        if not report["created"]:
            print("  Note: tenant already existed; missing pieces were filled in.")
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
        print(f"  Menu items  : {report['item_count']} added this run")
        print(f"  Admin URL   : {base}/admin/{restaurant.slug}")
        print(f"  Staff URL   : {base}/staff/{restaurant.slug}")
        print("  QR / ordering URLs (the ?k= token is what authorises the table):")
        for number, label, token in report["tables"]:
            print(
                f"    {(label or number):<18} "
                f"{base}/r/{restaurant.slug}/t/{number}?k={token}"
            )
        print(f"    {'Takeaway':<18} {base}/r/{restaurant.slug}/takeaway")

    print(f"\nAPI docs: {api}/docs")


if __name__ == "__main__":
    asyncio.run(seed())
