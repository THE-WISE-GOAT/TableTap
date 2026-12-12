"""Shared validation for image uploads that are not menu dishes."""

from __future__ import annotations

from fastapi import HTTPException, UploadFile, status

from app.services.images import ALLOWED_IMAGE_TYPES, MAX_UPLOAD_BYTES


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
    return data
