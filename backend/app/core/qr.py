"""High-resolution QR rendering for table cards.

Codes encode the full customer URL including the table's ``qr_token``, so a
printed card is the only way to order for that table. Level-H error correction
tolerates laminated, scratched and greasy tent cards.
"""

from __future__ import annotations

import io
from urllib.parse import quote

import qrcode
from qrcode.image.svg import SvgPathImage

from app.core.config import settings
from app.models import Restaurant, RestaurantTable

ERROR_CORRECTION = qrcode.constants.ERROR_CORRECT_H
QUIET_ZONE_MODULES = 4


def customer_url(restaurant: Restaurant, table: RestaurantTable) -> str:
    """The URL printed on a card.

    A physical table gets ``/r/{slug}/t/{number}?k={token}``; the takeaway
    counter gets ``/r/{slug}/takeaway`` (no token, no table session).
    """
    base = settings.public_base_url.rstrip("/")
    slug = quote(restaurant.slug, safe="")
    if getattr(table, "is_takeaway", False):
        return f"{base}/r/{slug}/takeaway"
    number = quote(table.table_number, safe="")
    token = quote(table.qr_token, safe="")
    return f"{base}/r/{slug}/t/{number}?k={token}"


def _new_qr(url: str) -> qrcode.QRCode:
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECTION,
        box_size=1,
        border=QUIET_ZONE_MODULES,
    )
    qr.add_data(url)
    qr.make(fit=True)
    return qr


def svg_bytes(url: str, *, box_size: int = 12) -> bytes:
    """Vector output — scales to any print size without resampling."""
    qr = _new_qr(url)
    qr.box_size = box_size
    image = qr.make_image(image_factory=SvgPathImage)
    buffer = io.BytesIO()
    image.save(buffer)
    return buffer.getvalue()


def png_bytes(url: str, *, min_size: int = 1024) -> bytes:
    """Raster output at least ``min_size`` pixels square (default 1024)."""
    qr = _new_qr(url)
    modules = qr.modules_count + 2 * QUIET_ZONE_MODULES
    qr.box_size = max(1, -(-min_size // modules))  # ceil division
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
