"""MenuItem image pipeline: validation, responsive WebP variants, blur placeholder.

One upload becomes three immutable files under ``uploads/<restaurant>/<item>/``
(320/640/960 px wide) plus a 24 px inline WebP used as the card's background
while the real image loads. Files are content-addressed by a version query in
the API response (derived from ``menu_items.updated_at``), so replacing a photo
never serves a stale cached copy even though the filenames stay stable.
"""

from __future__ import annotations

import base64
import shutil
import time
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
_MIME_ALIASES = {"image/jpg": "image/jpeg", "image/pjpeg": "image/jpeg"}
_PIL_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})

VARIANT_WIDTHS: tuple[tuple[str, int], ...] = (
    ("thumb", 320),
    ("medium", 640),
    ("large", 960),
)
WEBP_QUALITY = 75
BLUR_SIZE = 24
UPLOADS_URL_PREFIX = "/uploads"


class ImageError(ValueError):
    """The upload is not an acceptable image (bad type, unreadable, too large)."""


@dataclass(frozen=True, slots=True)
class StoredImage:
    thumb_url: str
    medium_url: str
    large_url: str
    blur_data_url: str

    @property
    def primary_url(self) -> str:
        """The `image_url` kept for backward compatibility (the 960px file)."""
        return self.large_url


def _normalise_mime(content_type: str | None) -> str:
    mime = (content_type or "").split(";", 1)[0].strip().lower()
    return _MIME_ALIASES.get(mime, mime)


def _prepare(data: bytes) -> Image.Image:
    """Validate and normalise an upload into RGB/RGBA, honouring EXIF rotation."""
    try:
        with Image.open(BytesIO(data)) as opened:
            if opened.format not in _PIL_FORMATS:
                raise ImageError("Upload a JPEG, PNG or WebP image")
            opened.load()
            image = ImageOps.exif_transpose(opened)
            if image is None:  # pragma: no cover - Pillow always returns a copy
                image = opened.copy()
            if image.mode not in ("RGB", "RGBA"):
                has_alpha = "A" in image.getbands() or (
                    image.mode == "P" and "transparency" in image.info
                )
                image = image.convert("RGBA" if has_alpha else "RGB")
            else:
                image = image.copy()
            return image
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        Image.DecompressionBombError,
    ) as exc:
        raise ImageError("The file is not a readable image") from exc


def _scaled(image: Image.Image, max_width: int) -> Image.Image:
    """Fit within `max_width`; never upscale, never crop."""
    if image.width <= max_width:
        return image.copy()
    height = max(1, round(image.height * (max_width / image.width)))
    return image.resize((max_width, height), Image.LANCZOS)


def _webp_bytes(image: Image.Image, *, quality: int) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="WEBP", quality=quality, method=6)
    return buffer.getvalue()


def _blur_data_url(image: Image.Image) -> str:
    small = image.convert("RGB").copy()
    small.thumbnail((BLUR_SIZE, BLUR_SIZE), Image.LANCZOS)
    encoded = base64.b64encode(_webp_bytes(small, quality=45)).decode("ascii")
    return f"data:image/webp;base64,{encoded}"


def process_and_store_image(
    *,
    data: bytes,
    content_type: str | None,
    restaurant_id: UUID,
    item_id: UUID,
    root: str | Path | None = None,
) -> StoredImage:
    """Validate, render the variants, and write them under the uploads root."""
    if _normalise_mime(content_type) not in ALLOWED_IMAGE_TYPES:
        raise ImageError("Upload a JPEG, PNG or WebP image")
    if not data:
        raise ImageError("The uploaded file is empty")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImageError("Images must be 5 MB or smaller")

    image = _prepare(data)
    payloads = {
        name: _webp_bytes(_scaled(image, width), quality=WEBP_QUALITY)
        for name, width in VARIANT_WIDTHS
    }
    blur = _blur_data_url(image)

    root_path = Path(root if root is not None else settings.uploads_root)
    directory = root_path / str(restaurant_id) / str(item_id)
    directory.mkdir(parents=True, exist_ok=True)
    # Write then replace so a concurrent request never reads a half-written file.
    for name, payload in payloads.items():
        target = directory / f"{name}.webp"
        temp = directory / f".{name}.{id(payload):x}.tmp"
        temp.write_bytes(payload)
        temp.replace(target)

    base = f"{UPLOADS_URL_PREFIX}/{restaurant_id}/{item_id}"
    return StoredImage(
        thumb_url=f"{base}/thumb.webp",
        medium_url=f"{base}/medium.webp",
        large_url=f"{base}/large.webp",
        blur_data_url=blur,
    )


AVATAR_SIZE = 256
AVATAR_QUALITY = 80
# A 5 MB compressed file can still decode to a huge canvas. Small photos of
# people are far below this, so reject the bomb before resizing it.
AVATAR_MAX_PIXELS = 50_000_000


def process_avatar(
    *,
    data: bytes,
    content_type: str | None,
    owner_id: UUID,
    root: str | Path | None = None,
) -> str:
    """Store one square 256 px WebP profile picture and return its URL.

    The URL carries a version query because the filename is stable and
    ``/uploads`` is served with a long immutable cache. A new photo therefore
    gets a new URL, and an old one never changes.
    """
    if _normalise_mime(content_type) not in ALLOWED_IMAGE_TYPES:
        raise ImageError("Upload a JPEG, PNG or WebP image")
    if not data:
        raise ImageError("The uploaded file is empty")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImageError("Images must be 5 MB or smaller")

    image = _prepare(data)
    if image.width * image.height > AVATAR_MAX_PIXELS:
        raise ImageError("The image is too large; use a photo under 50 megapixels")
    side = min(image.width, image.height)
    left = (image.width - side) // 2
    top = (image.height - side) // 2
    square = image.crop((left, top, left + side, top + side)).resize(
        (AVATAR_SIZE, AVATAR_SIZE), Image.LANCZOS
    )
    if square.mode == "RGBA":
        canvas = Image.new("RGB", square.size, (255, 255, 255))
        canvas.paste(square, mask=square.split()[3])
        square = canvas

    payload = _webp_bytes(square, quality=AVATAR_QUALITY)
    root_path = Path(root if root is not None else settings.uploads_root)
    directory = root_path / "avatars" / str(owner_id)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "avatar.webp"
    temp = directory / f".avatar.{time.time_ns()}.tmp"
    temp.write_bytes(payload)
    temp.replace(target)

    # Nanoseconds, not seconds: two uploads in the same second must not share
    # a URL, because /uploads is cached as immutable.
    return f"{UPLOADS_URL_PREFIX}/avatars/{owner_id}/avatar.webp?v={time.time_ns()}"


def delete_item_images(
    restaurant_id: UUID,
    item_id: UUID,
    *,
    root: str | Path | None = None,
) -> None:
    """Remove every variant for one item. Safe to call when none exist."""
    root_path = Path(root if root is not None else settings.uploads_root).resolve()
    target = (root_path / str(restaurant_id) / str(item_id)).resolve()
    if root_path not in target.parents:
        return
    shutil.rmtree(target, ignore_errors=True)


def image_urls_for(
    image_url: str | None,
    blur_data_url: str | None,
    *,
    version: int | None = None,
) -> dict[str, str | None] | None:
    """The ``image_urls`` payload for a stored image (or ``None``)."""
    if not image_url:
        return None

    if image_url.startswith(f"{UPLOADS_URL_PREFIX}/"):
        base = image_url.rsplit("/", 1)[0]
        suffix = f"?v={version}" if version else ""
        return {
            "thumb": f"{base}/thumb.webp{suffix}",
            "medium": f"{base}/medium.webp{suffix}",
            "large": f"{base}/large.webp{suffix}",
            "blur_data_url": blur_data_url,
        }

    # Legacy /media/ uploads (and seeded external URLs, if any) have no
    # responsive variants: serve the same file at all three descriptors.
    return {
        "thumb": image_url,
        "medium": image_url,
        "large": image_url,
        "blur_data_url": blur_data_url,
    }


def compress_webp(
    data: bytes, *, max_side: int = 1200, quality: int = 82
) -> bytes:
    """A single re-encoded WebP (used for subscription payment proofs)."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImageError("Images must be 5 MB or smaller")
    image = _prepare(data)
    image.thumbnail((max_side, max_side), Image.LANCZOS)
    return _webp_bytes(image, quality=quality)
