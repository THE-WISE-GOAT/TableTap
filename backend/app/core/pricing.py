"""Server-side order pricing and bill arithmetic.

Nothing here trusts a client: the only inputs are the menu item, the quantity,
the chosen modifier ids and an optional spice label. Prices come from the
database, are quantised with ``Decimal`` and are frozen into the line snapshot
that the bill later reads.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.core.money import NPR_QUANTUM, percent_of_npr, quantize_npr
from app.models import MenuItem, ModifierOption, SelectionType


class PricingError(ValueError):
    """The order cannot be priced as submitted (bad option, sold out, …)."""


@dataclass(frozen=True, slots=True)
class LinePricing:
    snapshot: dict[str, Any]
    unit_price_npr: Decimal
    line_total_npr: Decimal


def _money(value: Decimal) -> str:
    return f"{quantize_npr(value):.2f}"


def price_line(
    item: MenuItem,
    *,
    quantity: int,
    option_ids: list[uuid.UUID],
    spice: str | None,
    notes: str | None,
) -> LinePricing:
    """Validate options against the item's modifier groups and freeze the line."""
    if quantity < 1:
        raise PricingError("Quantity must be at least 1")
    if not item.is_available:
        raise PricingError(f"'{item.name}' is not available right now")

    if spice is not None:
        spice = spice.strip()[:40]
        if spice and not item.spice_customizable:
            raise PricingError(f"'{item.name}' does not take a spice selection")

    requested = list(dict.fromkeys(option_ids))  # de-duplicate, keep order
    if len(requested) != len(option_ids):
        raise PricingError("Duplicate modifier option in a line")

    # Only options attached to this item (through its groups) are selectable.
    allowed: dict[uuid.UUID, tuple[Any, ModifierOption]] = {
        option.id: (group, option)
        for group in item.modifier_groups
        for option in group.options
    }
    unknown = [str(option_id) for option_id in requested if option_id not in allowed]
    if unknown:
        raise PricingError(
            "Unknown modifier option for this item: " + ", ".join(unknown)
        )

    chosen_by_group: dict[uuid.UUID, list[ModifierOption]] = {}
    for option_id in requested:
        group, option = allowed[option_id]
        if not option.is_available:
            raise PricingError(f"Modifier '{option.name}' is not available")
        chosen_by_group.setdefault(group.id, []).append(option)

    for group in item.modifier_groups:
        chosen = chosen_by_group.get(group.id, [])
        if group.selection_type is SelectionType.SINGLE and len(chosen) > 1:
            raise PricingError(f"'{group.name}' allows only one selection")
        if group.selection_type is SelectionType.MULTI:
            if group.max_selections is not None and len(chosen) > group.max_selections:
                raise PricingError(
                    f"'{group.name}' allows at most {group.max_selections} selections"
                )
        if group.is_required and not chosen:
            raise PricingError(f"'{group.name}' is required")

    modifiers: list[dict[str, str]] = []
    unit_price = Decimal(item.base_price_npr)
    for option_id in requested:
        group, option = allowed[option_id]
        modifiers.append(
            {
                "group": group.name,
                "name": option.name,
                "price_delta_npr": _money(option.price_delta_npr),
            }
        )
        unit_price += Decimal(option.price_delta_npr)

    unit_price = quantize_npr(unit_price)
    line_total = quantize_npr(unit_price * quantity)

    snapshot: dict[str, Any] = {
        "menu_item_id": str(item.id),
        "name": item.name,
        "name_ne": item.name_ne,
        "base_price_npr": _money(item.base_price_npr),
        "quantity": quantity,
        "spice": spice or None,
        "modifiers": modifiers,
        "dietary_tags": list(item.dietary_tags or []),
        "allergen_warnings": list(item.allergen_warnings or []),
        "unit_price_npr": _money(unit_price),
        "line_total_npr": _money(line_total),
        "notes": (notes or "").strip()[:280] or None,
    }
    return LinePricing(snapshot=snapshot, unit_price_npr=unit_price, line_total_npr=line_total)


@dataclass(frozen=True, slots=True)
class BillTotals:
    subtotal: Decimal
    discount: Decimal
    service_charge: Decimal
    vat: Decimal
    grand_total: Decimal


def compute_bill_totals(
    subtotal: Decimal,
    *,
    vat_percent: Decimal,
    service_charge_percent: Decimal,
    discount: Decimal = Decimal("0.00"),
) -> BillTotals:
    """Subtotal → discount → service charge → VAT → grand total.

    VAT is charged on the discounted subtotal plus the service charge, which is
    how a Nepali restaurant bill is normally composed.
    """
    subtotal = quantize_npr(subtotal)
    discount = quantize_npr(discount)
    if discount < 0 or discount > subtotal:
        raise PricingError("Discount must be between 0 and the subtotal")

    service_charge = percent_of_npr(subtotal - discount, service_charge_percent)
    taxable = subtotal - discount + service_charge
    vat = percent_of_npr(taxable, vat_percent)
    grand_total = quantize_npr(taxable + vat)

    return BillTotals(
        subtotal=subtotal,
        discount=discount,
        service_charge=service_charge,
        vat=vat,
        grand_total=grand_total,
    )


def snapshot_total(snapshot: dict[str, Any]) -> Decimal:
    """Read the frozen line total back out of an order snapshot."""
    return quantize_npr(Decimal(str(snapshot.get("line_total_npr", "0"))))


__all__ = [
    "BillTotals",
    "LinePricing",
    "NPR_QUANTUM",
    "PricingError",
    "compute_bill_totals",
    "price_line",
    "snapshot_total",
]
