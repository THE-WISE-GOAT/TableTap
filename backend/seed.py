"""Development seed for TableTap.

Run from ``/backend``:      python seed.py
Inside Docker Compose:      docker compose exec backend python seed.py

Creates one realistic tenant — **Himalayan Spice & Cafe** (``himalayan-spice``,
Lazimpat, Kathmandu) — with six QR-coded tables, an admin and a staff account,
four menu categories, twelve dishes with dietary tags, and four reusable
modifier groups (spice levels and paid add-ons).

The seed is idempotent: if the slug already exists it prints the demo URLs and
exits without touching data. Development only — never run against production.
"""

from __future__ import annotations

import asyncio
import secrets
from decimal import Decimal
from typing import Any

from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db import SessionLocal
from app.models import (
    MenuCategory,
    MenuItem,
    ModifierGroup,
    ModifierOption,
    Restaurant,
    RestaurantTable,
    SelectionType,
    User,
    UserRole,
)

DEMO_SLUG = "himalayan-spice"
ADMIN_EMAIL = "admin@himalayanspice.test"
STAFF_EMAIL = "staff@himalayanspice.test"
ADMIN_PASSWORD = "Admin@123"
STAFF_PASSWORD = "Staff@123"

PASSWORD_HASH = PasswordHash.recommended()

# table_number, label
TABLES: list[tuple[str, str]] = [
    ("01", "Ground Floor 1"),
    ("02", "Ground Floor 2"),
    ("03", "Window 3"),
    ("04", "Rooftop 4"),
    ("05", "Rooftop 5"),
    ("06", "Garden 6"),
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


async def seed() -> None:
    async with SessionLocal() as session:
        existing = await session.scalar(
            select(Restaurant).where(Restaurant.slug == DEMO_SLUG)
        )
        if existing is not None:
            print(f"Tenant '{DEMO_SLUG}' already exists — nothing to do.")
            print(f"  Customer URL: {settings.public_base_url}/r/{DEMO_SLUG}/t/01")
            return

        restaurant = Restaurant(
            name="Himalayan Spice & Cafe",
            slug=DEMO_SLUG,
            address="Lazimpat Road, Kathmandu 44600",
            phone="+977-1-4422334",
            currency="NPR",
            vat_percent=Decimal("13.00"),
            service_charge_percent=Decimal("10.00"),
            esewa_product_code="EPAYTEST",
            # Placeholders — real values are envelope-encrypted by the service
            # layer. Never store a live gateway secret in the seed.
            esewa_secret_key=None,
            khalti_secret_key=None,
            is_active=True,
        )
        session.add(restaurant)
        await session.flush()  # assign restaurant.id before children

        tables = [
            RestaurantTable(
                restaurant_id=restaurant.id,
                table_number=number,
                label=label,
                qr_token=secrets.token_urlsafe(24),
            )
            for number, label in TABLES
        ]
        session.add_all(tables)

        session.add_all(
            [
                User(
                    restaurant_id=restaurant.id,
                    full_name="Anish Shrestha",
                    email=ADMIN_EMAIL,
                    hashed_password=PASSWORD_HASH.hash(ADMIN_PASSWORD),
                    role=UserRole.ADMIN,
                    is_active=True,
                ),
                User(
                    restaurant_id=restaurant.id,
                    full_name="Puja Tamang",
                    email=STAFF_EMAIL,
                    hashed_password=PASSWORD_HASH.hash(STAFF_PASSWORD),
                    role=UserRole.STAFF,
                    is_active=True,
                ),
            ]
        )

        groups: dict[str, ModifierGroup] = {}
        for group_name, selection_type, required, max_selections, options in MODIFIER_GROUPS:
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
        for category_payload in MENU:
            category = MenuCategory(
                restaurant_id=restaurant.id,
                name=category_payload["category"],
                name_ne=category_payload["name_ne"],
                sort_order=category_payload["sort_order"],
            )
            session.add(category)
            await session.flush()

            for item_payload in category_payload["items"]:
                item = MenuItem(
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
                session.add(item)
                item_count += 1

        await session.commit()

    base = settings.public_base_url
    print("Seed complete — Himalayan Spice & Cafe\n")
    print(f"  Tenant slug      : {DEMO_SLUG}")
    print(f"  Admin login      : {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
    print(f"  Staff login      : {STAFF_EMAIL} / {STAFF_PASSWORD}")
    print(f"  Tables           : {len(TABLES)}")
    print(f"  Menu items       : {item_count}")
    print(f"  Modifier groups  : {len(MODIFIER_GROUPS)}")
    print("\n  QR / ordering URLs (the ?k= token is what authorises the table):")
    for table in tables:
        print(
            f"    {(table.label or table.table_number):<14} "
            f"{base}/r/{DEMO_SLUG}/t/{table.table_number}?k={table.qr_token}"
        )
    print(f"    {'Takeaway':<14} {base}/r/{DEMO_SLUG}/takeaway")
    print(f"\n  API docs         : {settings.api_base_url}/docs")


if __name__ == "__main__":
    asyncio.run(seed())
