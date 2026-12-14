"""Repair modifier assignments on menus seeded by an older starter pack.

Earlier packs attached the "Spice Level" group to every burger, wrap and
fried-chicken dish, so the diner app offered a heat choice on food that cannot
take one. The catalogs now assign spice per item. This helper brings an
existing tenant in line without touching anything a guest has ordered.

Rules
-----
* A dish whose name is still in its starter catalog follows the catalog: it
  keeps every catalog add-on group and keeps the spice group only when the
  catalog marks it spicy. Missing catalog groups are reattached.
* A custom dish (no catalog match) keeps the admin's choice. The attached
  groups are the source of truth: a spice group with ``spice_customizable``
  off is corrected on, and the flag alone (no group) is corrected off.
* The script only adds or removes ``menu_item_modifier_groups`` links and
  updates ``menu_items.spice_customizable``. It never deletes a dish, group,
  option, photo, order, table or price.
* It is idempotent: a second run reports 0 changes. Dry run is the default.

Usage (from ``/backend``, or ``docker exec tabletap-backend python …``)::

    python repair_menu_modifiers.py                       # report only
    python repair_menu_modifiers.py --apply               # all tenants
    python repair_menu_modifiers.py --apply --restaurant himalayan-spice
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.menu_spec import is_spice_group
from app.core.starter_templates import StarterTemplate, TemplateItem, get_template
from app.db import SessionLocal, engine
from app.models import (
    MenuCategory,
    MenuItem,
    ModifierGroup,
    ModifierOption,
    Restaurant,
)

MAX_REPORTED_CHANGES = 25


@dataclass
class TenantReport:
    slug: str
    template: str | None
    changes: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def _catalog_index(template: StarterTemplate | None) -> dict[str, TemplateItem]:
    """Map item name -> TemplateItem for one pack (names are unique in a pack)."""
    if template is None:
        return {}
    return {
        spec.name: spec
        for category in template.categories
        for spec in category.items
    }


async def _spice_group(
    session: AsyncSession,
    restaurant: Restaurant,
    template: StarterTemplate | None,
) -> ModifierGroup | None:
    """Find the tenant's spice group, creating it from the pack if missing."""
    groups = (
        await session.scalars(
            select(ModifierGroup)
            .where(ModifierGroup.restaurant_id == restaurant.id)
            .options(selectinload(ModifierGroup.options))
        )
    ).all()
    existing = [group for group in groups if is_spice_group(group.name)]
    if existing:
        exact = [group for group in existing if group.name.strip().lower() == "spice level"]
        return (exact or existing)[0]

    spec = next(
        (group for group in (template.groups if template else ()) if is_spice_group(group.name)),
        None,
    )
    if spec is None:
        return None

    group = ModifierGroup(
        restaurant_id=restaurant.id,
        name=spec.name,
        selection_type=spec.selection_type,
        is_required=spec.is_required,
        max_selections=spec.max_selections,
        sort_order=len(groups),
    )
    session.add(group)
    await session.flush()
    for position, option_spec in enumerate(spec.options):
        session.add(
            ModifierOption(
                restaurant_id=restaurant.id,
                group_id=group.id,
                name=option_spec.name,
                price_delta_npr=Decimal(option_spec.price_delta_npr),
                is_default=option_spec.is_default,
                sort_order=position,
            )
        )
    await session.flush()
    await session.refresh(group, attribute_names=["options"])
    return group


async def repair_tenant(
    session: AsyncSession,
    restaurant: Restaurant,
    *,
    apply: bool,
) -> TenantReport:
    try:
        template = get_template(restaurant.starter_template)
    except ValueError:
        template = None

    report = TenantReport(
        slug=restaurant.slug,
        template=template.code if template else restaurant.starter_template,
    )
    catalog = _catalog_index(template)
    spice_group = await _spice_group(session, restaurant, template)
    spice_group_id = spice_group.id if spice_group else None
    tenant_groups = (
        await session.scalars(
            select(ModifierGroup).where(
                ModifierGroup.restaurant_id == restaurant.id
            )
        )
    ).all()
    groups_by_name = {group.name: group for group in tenant_groups}

    categories = (
        await session.scalars(
            select(MenuCategory)
            .where(MenuCategory.restaurant_id == restaurant.id)
            .options(
                selectinload(MenuCategory.items).selectinload(MenuItem.modifier_groups)
            )
        )
    ).all()

    for category in categories:
        for item in category.items:
            spec = catalog.get(item.name)

            # A catalog dish also keeps every non-spice group the catalog lists.
            # Older packs dropped add-on groups from spicy dishes; restore them.
            if spec is not None:
                for name in spec.groups:
                    if is_spice_group(name):
                        continue
                    group = groups_by_name.get(name)
                    if group is not None and group not in item.modifier_groups:
                        item.modifier_groups = [*item.modifier_groups, group]
                        report.changes.append(
                            f"{item.name}: reattached {group.name}"
                        )

            attached = [g for g in item.modifier_groups if is_spice_group(g.name)]
            has_link = bool(attached)

            if spec is not None:
                want = spec.spice
            else:
                # Custom dish: keep the admin's intent, but the group is a fact.
                want = item.spice_customizable or has_link

            if want and not has_link:
                if spice_group_id is None:
                    report.skipped.append(
                        f"{item.name}: needs a spice group, but the pack has none"
                    )
                    want = False
                else:
                    item.modifier_groups = [*item.modifier_groups, spice_group]
                    has_link = True
                    report.changes.append(f"{item.name}: attached {spice_group.name}")

            if not want and has_link:
                removed = ", ".join(group.name for group in attached)
                item.modifier_groups = [
                    group for group in item.modifier_groups if not is_spice_group(group.name)
                ]
                has_link = False
                report.changes.append(f"{item.name}: removed {removed}")

            new_flag = has_link
            if item.spice_customizable != new_flag:
                item.spice_customizable = new_flag
                report.changes.append(
                    f"{item.name}: spice_customizable {not new_flag} -> {new_flag}"
                )

    if apply:
        await session.commit()
    else:
        await session.rollback()
    return report


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write the changes (default is a dry run)",
    )
    parser.add_argument(
        "--restaurant",
        metavar="SLUG",
        help="only repair this restaurant slug",
    )
    return parser.parse_args()


async def main() -> None:
    args = _parse_args()
    # Read the slugs first, then use one session per tenant. A dry run rolls
    # back, which expires loaded rows, so sharing a session would try to reload
    # the next tenant outside the async greenlet.
    async with SessionLocal() as session:
        query = select(Restaurant.slug).order_by(Restaurant.slug)
        if args.restaurant:
            query = query.where(Restaurant.slug == args.restaurant.strip())
        slugs = list((await session.scalars(query)).all())
    if not slugs:
        await engine.dispose()
        raise SystemExit(
            f"No restaurant found for slug {args.restaurant!r}"
            if args.restaurant
            else "No restaurants in this database"
        )

    total = 0
    for slug in slugs:
        async with SessionLocal() as session:
            restaurant = await session.scalar(
                select(Restaurant).where(Restaurant.slug == slug)
            )
            if restaurant is None:
                continue
            report = await repair_tenant(session, restaurant, apply=args.apply)
            total += len(report.changes)
            mode = "applied" if args.apply else "would apply"
            print(
                f"{report.slug} [{report.template or 'no template'}]: "
                f"{mode} {len(report.changes)} change(s)"
            )
            for change in report.changes[:MAX_REPORTED_CHANGES]:
                print(f"  - {change}")
            if len(report.changes) > MAX_REPORTED_CHANGES:
                print(f"  … and {len(report.changes) - MAX_REPORTED_CHANGES} more")
            for note in report.skipped:
                print(f"  ! {note}")

    await engine.dispose()
    print(f"\n{total} change(s) {'applied' if args.apply else 'found (dry run)'}.")


if __name__ == "__main__":
    asyncio.run(main())
