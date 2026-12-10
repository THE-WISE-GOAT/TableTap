"""Starter packs: the menu, tables, branding and billing a new tenant gets.

Creating a restaurant from a template must need no manual setup: it becomes
orderable on its subdomain immediately. Three packs cover the common Nepali
formats — quick service, cafe/bakery and a Thakali kitchen.

Each pack carries 100 menu items (food, sides, drinks and desserts) with
add-on groups, allergies, Nepali names where they matter, and a photo from
``frontend/public/assets/menu``. The data lives in ``app/core/catalogs`` so one
cuisine can be reviewed on its own; this module holds the pack-level defaults.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.catalogs import cafe_bakery, fast_food, thakali_kitchen
from app.core.menu_spec import (
    MENU_IMAGE_DIR,
    TemplateCategory,
    is_spice_group,
    TemplateGroup,
    TemplateItem,
    TemplateOption,
    group,
    item,
    option,
)

DEFAULT_VAT = "13.00"

__all__ = [
    "CAFE_BAKERY",
    "DEFAULT_VAT",
    "FAST_FOOD",
    "MENU_IMAGE_DIR",
    "STARTER_TEMPLATES",
    "TEMPLATES_BY_CODE",
    "StarterTemplate",
    "TemplateCategory",
    "TemplateGroup",
    "TemplateItem",
    "TemplateOption",
    "get_template",
    "group",
    "item",
    "option",
]


@dataclass(frozen=True, slots=True)
class StarterTemplate:
    code: str
    name: str
    description: str
    primary_color: str
    accent_color: str
    receipt_header: str
    receipt_footer: str
    service_charge_percent: str
    groups: tuple[TemplateGroup, ...]
    categories: tuple[TemplateCategory, ...]
    table_labels: tuple[str, ...] = field(default=())

    @property
    def item_count(self) -> int:
        return sum(len(category.items) for category in self.categories)


FAST_FOOD = StarterTemplate(
    code="fast-food",
    name="Fast Food",
    description=(
        "Burgers, fried chicken, fries, wraps, momo combos, pizza, shakes and "
        "desserts for quick counter service. No service charge by default."
    ),
    primary_color="#dc2626",
    accent_color="#f59e0b",
    receipt_header="Fast food, fast service.",
    receipt_footer="Order again from your table. Thank you!",
    service_charge_percent="0.00",
    table_labels=tuple(f"Table {number}" for number in range(1, 11)),
    groups=fast_food.GROUPS,
    categories=fast_food.CATEGORIES,
)

CAFE_BAKERY = StarterTemplate(
    code="cafe-bakery",
    name="Cafe & Bakery",
    description=(
        "Espresso and iced coffee, teas, pastries, cakes, cookies, sandwiches "
        "and brunch with milk, syrup and sandwich add-ons."
    ),
    primary_color="#78350f",
    accent_color="#d97706",
    receipt_header="Brewed fresh, baked daily.",
    receipt_footer="Thank you. See you for the next cup.",
    service_charge_percent="10.00",
    table_labels=tuple(f"Table {number}" for number in range(1, 11)),
    groups=cafe_bakery.GROUPS,
    categories=cafe_bakery.CATEGORIES,
)

THAKALI_KITCHEN = StarterTemplate(
    code="thakali-kitchen",
    name="Thakali Kitchen",
    description=(
        "Thakali sets with dal, bhat and tarkari, plus gundruk, aloo tama, "
        "sekuwa, sukuti, dhido and khaja. Spice level is a required choice."
    ),
    primary_color="#b45309",
    accent_color="#166534",
    receipt_header="Ghar ko swad, Thakali style.",
    receipt_footer="Dhanyabad! Please come again with your family.",
    service_charge_percent="10.00",
    table_labels=tuple(f"Table {number}" for number in range(1, 11)),
    groups=thakali_kitchen.GROUPS,
    categories=thakali_kitchen.CATEGORIES,
)

STARTER_TEMPLATES: tuple[StarterTemplate, ...] = (
    FAST_FOOD,
    CAFE_BAKERY,
    THAKALI_KITCHEN,
)

TEMPLATES_BY_CODE: dict[str, StarterTemplate] = {
    template.code: template for template in STARTER_TEMPLATES
}


def _spice_assignment_errors(template: StarterTemplate) -> list[str]:
    """Spice is explicit per item: the flag and the group must agree."""
    errors: list[str] = []
    for category in template.categories:
        for spec in category.items:
            has_group = any(is_spice_group(name) for name in spec.groups)
            if bool(spec.spice) != has_group:
                state = "has the spice group but spice=False" if has_group else (
                    "is spicy but has no spice group"
                )
                errors.append(f"{template.code}/{spec.name}: {state}")
    return errors


_ASSIGNMENT_ERRORS = [
    error
    for template in STARTER_TEMPLATES
    for error in _spice_assignment_errors(template)
]
if _ASSIGNMENT_ERRORS:
    raise ValueError(
        "Starter catalogs must assign the spice group explicitly; fix:\n  "
        + "\n  ".join(_ASSIGNMENT_ERRORS)
    )


def get_template(code: str | None) -> StarterTemplate | None:
    """Look up a template by code. ``None`` means "create an empty tenant"."""
    if code is None or not code.strip():
        return None
    template = TEMPLATES_BY_CODE.get(code.strip().lower())
    if template is None:
        names = ", ".join(TEMPLATES_BY_CODE)
        raise ValueError(f"Unknown starter template {code!r}; choose one of {names}")
    return template
