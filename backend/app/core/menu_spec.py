"""Plain data shapes for starter menus.

Kept separate from ``starter_templates`` so the per-cuisine catalog modules can
import the helpers without importing the templates that use them. Prices are
NPR strings; the database stores ``Decimal`` and nothing is computed with
floats.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models import SelectionType

MENU_IMAGE_DIR = "/assets/menu"

#: The one group name that means "how hot do you want it?". Item assignment is
#: explicit: an item carries this group only when the catalog marks it spicy.
SPICE_GROUP_NAME = "Spice Level"

_SPICE_MARKERS = ("spice",)


def is_spice_group(name: str) -> bool:
    """True for a group that asks for a heat level, e.g. "Spice Level"."""
    lowered = name.strip().lower()
    return any(marker in lowered for marker in _SPICE_MARKERS)


@dataclass(frozen=True, slots=True)
class TemplateOption:
    name: str
    price_delta_npr: str = "0.00"
    is_default: bool = False


@dataclass(frozen=True, slots=True)
class TemplateGroup:
    name: str
    selection_type: SelectionType
    options: tuple[TemplateOption, ...]
    is_required: bool = False
    max_selections: int | None = None


@dataclass(frozen=True, slots=True)
class TemplateItem:
    name: str
    price_npr: str
    description: str
    image: str
    dietary_tags: tuple[str, ...] = ()
    allergens: tuple[str, ...] = ()
    groups: tuple[str, ...] = ()
    spice: bool = False
    name_ne: str | None = None
    description_ne: str | None = None

    @property
    def image_url(self) -> str:
        """Public path served by the frontend (``frontend/public``)."""
        return f"{MENU_IMAGE_DIR}/{self.image}.webp"


@dataclass(frozen=True, slots=True)
class TemplateCategory:
    name: str
    items: tuple[TemplateItem, ...]
    name_ne: str | None = None


def option(name: str, delta: str = "0.00", default: bool = False) -> TemplateOption:
    return TemplateOption(name=name, price_delta_npr=delta, is_default=default)


def group(
    name: str,
    selection_type: SelectionType,
    options: tuple[TemplateOption, ...],
    *,
    required: bool = False,
    max_selections: int | None = None,
) -> TemplateGroup:
    return TemplateGroup(
        name=name,
        selection_type=selection_type,
        options=options,
        is_required=required,
        max_selections=max_selections,
    )


def item(
    name: str,
    price: str,
    description: str,
    image: str,
    *,
    tags: tuple[str, ...] = (),
    allergens: tuple[str, ...] = (),
    groups: tuple[str, ...] = (),
    spice: bool = False,
    name_ne: str | None = None,
    description_ne: str | None = None,
) -> TemplateItem:
    return TemplateItem(
        name=name,
        price_npr=price,
        description=description,
        image=image,
        dietary_tags=tags,
        allergens=allergens,
        groups=groups,
        spice=spice,
        name_ne=name_ne,
        description_ne=description_ne,
    )
