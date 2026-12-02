"""Produce-photo storage. `local` writes to disk (served at /uploads); `s3` uploads to any S3-compatible
bucket (AWS S3, Cloudflare R2, MinIO) using credentials from environment variables.

Uploads are validated by decoding with Pillow, size-limited, re-encoded to JPEG (which strips EXIF,
including any embedded GPS location) and stored under a random name.
"""
import io
import secrets
from pathlib import Path

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

from ..config import settings

ALLOWED = {"JPEG", "PNG", "WEBP"}


def sanitize_image(raw: bytes) -> bytes:
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Image must be under {settings.max_upload_mb} MB")
    try:
        img = Image.open(io.BytesIO(raw))
        img.verify()
        img = Image.open(io.BytesIO(raw))
    except (UnidentifiedImageError, OSError):
        raise HTTPException(415, "File is not a valid image")
    if img.format not in ALLOWED:
        raise HTTPException(415, "Only JPEG, PNG or WEBP images are allowed")
    img = img.convert("RGB")
    img.thumbnail((1600, 1600))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue()


def store_image(raw: bytes, folder: str = "produce") -> str:
    data = sanitize_image(raw)
    name = f"{folder}/{secrets.token_hex(16)}.jpg"
    if settings.storage_backend == "s3":
        try:
            import boto3  # optional dependency
        except ImportError:  # pragma: no cover
            raise HTTPException(500, "S3 storage selected but boto3 is not installed")
        s3 = boto3.client("s3", endpoint_url=settings.s3_endpoint_url or None,
                          aws_access_key_id=settings.s3_access_key, aws_secret_access_key=settings.s3_secret_key)
        s3.put_object(Bucket=settings.s3_bucket, Key=name, Body=data, ContentType="image/jpeg")
        return f"{settings.s3_public_base_url.rstrip('/')}/{name}"
    path = Path(settings.upload_dir) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return f"/uploads/{name}"
