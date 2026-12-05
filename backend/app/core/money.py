"""NPR money helpers.

The database stores money as ``Numeric(10, 2)`` rupees and Pydantic hands it
to the API as a decimal string. Python-side math uses ``Decimal`` exclusively —
a float never touches a price.

Gateway units differ, which is why this module exists:

* **Khalti** takes paisa (integer) — ``npr_to_paisa``.
* **eSewa** takes rupees as a two-decimal string — ``rupees_str``.

Rounding is half-up at the paisa, applied once when a bill is computed.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

NPR_QUANTUM = Decimal("0.01")
PAISA_PER_RUPEE = 100


def quantize_npr(amount: Decimal | int | str | float) -> Decimal:
    """Normalise any amount to two decimal places, half-up."""
    return Decimal(str(amount)).quantize(NPR_QUANTUM, rounding=ROUND_HALF_UP)


def percent_of_npr(amount: Decimal | str, percent: Decimal | str) -> Decimal:
    """Apply a percentage (e.g. 10% service charge) and round to the paisa."""
    base = Decimal(str(amount))
    rate = Decimal(str(percent)) / Decimal(100)
    return quantize_npr(base * rate)


def npr_to_paisa(amount: Decimal | str) -> int:
    """Khalti's unit: 240.50 NPR -> 24050 paisa."""
    return int((Decimal(str(amount)) * PAISA_PER_RUPEE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def paisa_to_npr(amount_paisa: int) -> Decimal:
    return quantize_npr(Decimal(amount_paisa) / PAISA_PER_RUPEE)


def rupees_str(amount: Decimal | str) -> str:
    """eSewa-compatible two-decimal string, e.g. ``"240.50"``."""
    return f"{quantize_npr(amount):.2f}"


def format_npr(amount: Decimal | str, *, symbol: str = "रू") -> str:
    """Display format with Nepali lakh/crore grouping: ``रू 1,23,45,678.90``."""
    value = quantize_npr(amount)
    sign = "-" if value < 0 else ""
    rupees, paisa = divmod(abs(value), Decimal(1))

    digits = f"{int(rupees)}"
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        grouped = ",".join(groups + [tail])
    else:
        grouped = digits

    return f"{sign}{symbol} {grouped}.{int(paisa * 100):02d}"
