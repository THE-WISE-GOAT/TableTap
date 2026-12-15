"""Shared validation and storage for profile pictures.

Kept separate from the menu image helpers so both the staff and superadmin
profile routes get the same checks and the same error messages.
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.services.images import (
    ALLOWED_IMAGE_TYPES,
    MAX_UPLOAD_BYTES,
    ImageError,
    process_avatar,
)

# The first bytes must match the declared type. Pillow repeats this check, but
# an early, cheap rejection keeps garbage out of the decoder.
_JPEG = b"\xff\xd8\xff"
_PNG = b"\x89PNG\r\n\x1a\n"


def _has_image_signature(data: bytes) -> bool:
    if data.startswith(_JPEG) or data.startswith(_PNG):
        return True
    return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"


async def read_image_upload(file: UploadFile) -> bytes:
    """Read an image upload and fail with a clear, small error."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a JPEG, PNG or WebP image",
        )
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Images must be 5 MB or smaller",
        )
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty",
        )
    if not _has_image_signature(data):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The file is not a readable JPEG, PNG or WebP image",
        )
    return data


async def save_avatar(*, file: UploadFile, owner_id: uuid.UUID) -> str:
    """Validate, crop and store one profile picture; return its versioned URL."""
    data = await read_image_upload(file)
    try:
        return await run_in_threadpool(
            process_avatar,
            data=data,
            content_type=file.content_type,
            owner_id=owner_id,
        )
    except ImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "The profile picture could not be saved. Ask an administrator "
                "to check that the uploads folder is writable."
            ),
        ) from exc
