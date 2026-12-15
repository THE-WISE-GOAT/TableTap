"""Apply a starter pack to a tenant.

One call gives a restaurant everything it needs to take an order: tables with
QR tokens, a takeaway counter, a menu, add-on groups, photos, branding and
billing defaults. Every row carries the ``restaurant_id``, so the tenant is
isolated from the first request.

``provision_starter_pack`` is safe to call twice: it skips table numbers and
menu rows that already exist. ``sync_template_menu(..., replace=True)`` is the
converging variant the demo seed uses — it adds what is missing, updates what
changed, and removes menu rows that are no longer in the catalog, so a catalog
of 100 items stays exactly 100 on every run.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.menu_spec import is_spice_group
from app.core.starter_templates import (
    DEFAULT_VAT,
    StarterTemplate,
    get_template,
)
from app.models import (
    MenuCategory,
    MenuItem,
    ModifierGroup,
    ModifierOption,
    Restaurant,
    RestaurantTable,
)

DINE_IN_TABLES = 10


@dataclass(frozen=True, slots=True)
class ProvisionSummary:
    """What the starter pack added, for the Superadmin response and the CLI."""

    template: str
    tables: int
    categories: int
    items: int
    groups: int


def _apply_branding(restaurant: Restaurant, template: StarterTemplate) -> None:
    restaurant.starter_template = template.code
    restaurant.primary_color = template.primary_color
    restaurant.accent_color = template.accent_color
    restaurant.receipt_header = template.receipt_header
    restaurant.receipt_footer = template.receipt_footer
    restaurant.currency = "NPR"
    restaurant.vat_percent = Decimal(DEFAULT_VAT)
    restaurant.service_charge_percent = Decimal(template.service_charge_percent)


async def _ensure_tables(
    session: AsyncSession, restaurant: Restaurant, template: StarterTemplate
) -> int:
    existing_numbers = set(
        (
            await session.scalars(
                select(RestaurantTable.table_number).where(
                    RestaurantTable.restaurant_id == restaurant.id
                )
            )
        ).all()
    )

    added = 0
    for number in range(1, DINE_IN_TABLES + 1):
        table_number = f"{number:02d}"
        if table_number in existing_numbers:
            continue
        label = (
            template.table_labels[number - 1]
            if len(template.table_labels) >= number
            else f"Table {number}"
        )
        session.add(
            RestaurantTable(
                restaurant_id=restaurant.id,
                table_number=table_number,
                label=label,
                qr_token=secrets.token_urlsafe(24),
                is_takeaway=False,
            )
        )
        added += 1

    if "TA" not in existing_numbers:
        session.add(
            RestaurantTable(
                restaurant_id=restaurant.id,
                table_number="TA",
                label="Takeaway counter",
                qr_token=secrets.token_urlsafe(24),
                is_takeaway=True,
            )
        )
        added += 1
    await session.flush()
    return added


async def _ensure_groups(
    session: AsyncSession, restaurant: Restaurant, template: StarterTemplate
) -> dict[str, ModifierGroup]:
    existing = {
        group.name: group
        for group in (
            await session.scalars(
                select(ModifierGroup).where(
                    ModifierGroup.restaurant_id == restaurant.id
                )
            )
        ).all()
    }
    wanted = {spec.name for spec in template.groups}
    for name, group in list(existing.items()):
        if name not in wanted:
            await session.delete(group)
            existing.pop(name)

    groups: dict[str, ModifierGroup] = {}
    for sort_order, spec in enumerate(template.groups):
        group = existing.get(spec.name)
        if group is None:
            group = ModifierGroup(
                restaurant_id=restaurant.id,
                name=spec.name,
                selection_type=spec.selection_type,
                is_required=spec.is_required,
                max_selections=spec.max_selections,
                sort_order=sort_order,
            )
            session.add(group)
        else:
            group.selection_type = spec.selection_type
            group.is_required = spec.is_required
            group.max_selections = spec.max_selections
            group.sort_order = sort_order
        await session.flush()

        current_options = {
            option.name: option
            for option in (
                await session.scalars(
                    select(ModifierOption).where(
                        ModifierOption.group_id == group.id
                    )
                )
            ).all()
        }
        wanted_options = {option.name for option in spec.options}
        for name, option in list(current_options.items()):
            if name not in wanted_options:
                await session.delete(option)
                current_options.pop(name)
        for position, option_spec in enumerate(spec.options):
            option = current_options.get(option_spec.name)
            if option is None:
                option = ModifierOption(
                    restaurant_id=restaurant.id,
                    group_id=group.id,
                    name=option_spec.name,
                    price_delta_npr=Decimal(option_spec.price_delta_npr),
                    is_default=option_spec.is_default,
                    sort_order=position,
                )
                session.add(option)
            else:
                option.price_delta_npr = Decimal(option_spec.price_delta_npr)
                option.is_default = option_spec.is_default
                option.sort_order = position
        groups[spec.name] = group
    await session.flush()
    return groups


async def sync_template_menu(
    session: AsyncSession,
    restaurant: Restaurant,
    template_code: str,
    *,
    replace: bool = False,
) -> ProvisionSummary | None:
    """Bring a tenant's menu in line with a template.

    With ``replace=False`` nothing happens once the tenant has any category, so
    a normal create never wipes data. With ``replace=True`` the menu converges
    to the catalog exactly: extra categories, items and groups are removed.
    """
    template = get_template(template_code)
    if template is None:
        return None

    categories = (
        await session.scalars(
            select(MenuCategory).where(
                MenuCategory.restaurant_id == restaurant.id
            )
        )
    ).all()
    if categories and not replace:
        return ProvisionSummary(
            template=template.code, tables=0, categories=0, items=0, groups=0
        )

    wanted_categories = {spec.name for spec in template.categories}
    for category in categories:
        if category.name not in wanted_categories:
            await session.delete(category)
    await session.flush()

    groups = await _ensure_groups(session, restaurant, template)

    existing_categories = {
        category.name: category
        for category in (
            await session.scalars(
                select(MenuCategory).where(
                    MenuCategory.restaurant_id == restaurant.id
                )
            )
        ).all()
    }

    for sort_order, category_spec in enumerate(template.categories):
        category = existing_categories.get(category_spec.name)
        if category is None:
            category = MenuCategory(
                restaurant_id=restaurant.id,
                name=category_spec.name,
                name_ne=category_spec.name_ne,
                sort_order=sort_order,
            )
            session.add(category)
            await session.flush()
            existing_categories[category_spec.name] = category
        else:
            category.name_ne = category_spec.name_ne
            category.sort_order = sort_order

        current_items = {
            menu_item.name: menu_item
            for menu_item in (
                await session.scalars(
                    select(MenuItem).where(MenuItem.category_id == category.id)
                )
            ).all()
        }
        wanted_items = {spec.name for spec in category_spec.items}
        for name, menu_item in list(current_items.items()):
            if name not in wanted_items:
                await session.delete(menu_item)
                current_items.pop(name)

        for item_spec in category_spec.items:
            menu_item = current_items.get(item_spec.name)
            if menu_item is None:
                menu_item = MenuItem(
                    restaurant_id=restaurant.id,
                    category_id=category.id,
                    name=item_spec.name,
                )
                session.add(menu_item)
            menu_item.name_ne = item_spec.name_ne
            menu_item.description = item_spec.description
            menu_item.description_ne = item_spec.description_ne
            menu_item.base_price_npr = Decimal(item_spec.price_npr)
            menu_item.image_url = item_spec.image_url
            menu_item.is_available = True
            menu_item.dietary_tags = list(item_spec.dietary_tags)
            menu_item.allergen_warnings = list(item_spec.allergens)
            # Spice is a per-item choice, not a category default. The catalog
            # lists "Spice Level" only on dishes that take it; keep the flag and
            # the group in lockstep so the diner never sees spice on a burger,
            # drink or dessert that does not support it.
            menu_item.spice_customizable = item_spec.spice
            assigned = [groups[name] for name in item_spec.groups if name in groups]
            # Keep every add-on group the catalog lists; drop only the spice
            # group when the dish is not marked spicy.
            menu_item.modifier_groups = [
                group
                for group in assigned
                if item_spec.spice or not is_spice_group(group.name)
            ]
    await session.flush()

    return ProvisionSummary(
        template=template.code,
        tables=0,
        categories=len(template.categories),
        items=template.item_count,
        groups=len(template.groups),
    )


async def provision_starter_pack(
    session: AsyncSession,
    restaurant: Restaurant,
    template_code: str | None,
) -> ProvisionSummary | None:
    """Provision ``restaurant`` from a template. ``None`` creates nothing."""
    template = get_template(template_code)
    if template is None:
        return None

    _apply_branding(restaurant, template)
    tables_added = await _ensure_tables(session, restaurant, template)
    summary = await sync_template_menu(
        session, restaurant, template.code, replace=False
    )
    assert summary is not None
    return ProvisionSummary(
        template=summary.template,
        tables=tables_added,
        categories=summary.categories,
        items=summary.items,
        groups=summary.groups,
    )
