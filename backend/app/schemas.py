"""Pydantic v2 response models for the public menu surface.

Decimal columns serialise as strings (``"220.00"``) so no binary float ever
touches a price between PostgreSQL and the browser.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ModifierOptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    price_delta_npr: Decimal
    is_default: bool
    is_available: bool


class ModifierGroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    selection_type: str
    is_required: bool
    max_selections: int | None = None
    options: list[ModifierOptionOut]


class ItemImageUrlsOut(BaseModel):
    """Responsive variants; ``image_url`` on the item remains the 960px file."""

    thumb: str
    medium: str
    large: str
    blur_data_url: str | None = None


class MenuItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    name_ne: str | None = None
    description: str | None = None
    description_ne: str | None = None
    base_price_npr: Decimal = Field(description="Price in NPR, two decimals")
    image_url: str | None = None
    image_urls: ItemImageUrlsOut | None = None
    is_available: bool
    dietary_tags: list[str]
    allergen_warnings: list[str]
    spice_customizable: bool
    modifier_groups: list[ModifierGroupOut] = Field(default_factory=list)


class MenuCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    name_ne: str | None
    sort_order: int
    items: list[MenuItemOut]


class RestaurantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    address: str | None
    phone: str | None
    currency: str
    vat_percent: Decimal
    service_charge_percent: Decimal
    primary_color: str
    accent_color: str
    logo_url: str | None = None
    is_active: bool


class TableRefOut(BaseModel):
    table_number: str
    label: str | None


class MenuContextOut(BaseModel):
    """Everything a scan needs in one cacheable payload."""

    restaurant: RestaurantOut
    mode: Literal["dine_in", "takeaway"]
    table: TableRefOut | None
    categories: list[MenuCategoryOut]
    revision: datetime
