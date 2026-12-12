"""Nepali mobile number normalisation for customer contact fields.

Takeaway orders need a phone number the counter can call. Nepali diners type it
in several ways — ``9812345678``, ``+977 9812345678``, ``0981-234-5678`` — so
the API stores one canonical 10-digit local form.

Accepted: 10 digits starting with 96 (Smart Cell), 97 (Ncell) or 98 (NTC),
with an optional ``+977``, ``00977``, ``977`` or leading ``0`` prefix.
"""

from __future__ import annotations

import re

_NON_DIGIT = re.compile(r"\D+")
_MOBILE = re.compile(r"^9[678]\d{8}$")


def normalize_nepali_mobile(value: str | None) -> str | None:
    """Return the 10-digit local number, or ``None`` when it is not valid."""
    if value is None:
        return None
    digits = _NON_DIGIT.sub("", value)
    if digits.startswith("00977"):
        digits = digits[5:]
    elif digits.startswith("977") and len(digits) == 13:
        digits = digits[3:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if _MOBILE.fullmatch(digits) else None
