"""Storage abstraction and secure file upload validation.

Uses LocalStorageBackend in development/tests. Designed to be replaced cleanly
with an AWS S3 backend in production without changing profile services or DB schema.
"""

from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path
from typing import Protocol

from fastapi import HTTPException, UploadFile, status

from app.core.config import Settings
from app.models.profile import MediaPurpose

ALLOWED_PHOTO_TYPES: dict[str, set[str]] = {
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/webp": {".webp"},
}

ALLOWED_DOCUMENT_TYPES: dict[str, set[str]] = {
    **ALLOWED_PHOTO_TYPES,
    "application/pdf": {".pdf"},
    "text/plain": {".txt"},
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {".docx"},
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(raw_name: str | None) -> str:
    base = Path(raw_name or "file").name.strip()
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    return (cleaned or "upload")[:120]


def _matches_magic_bytes(mime_type: str, data: bytes) -> bool:
    if mime_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if mime_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if mime_type == "application/pdf":
        return data.startswith(b"%PDF-")
    if mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return data.startswith(b"PK\x03\x04")
    if mime_type == "text/plain":
        return b"\x00" not in data[:1024]
    return False


def validate_upload_bytes(
    *,
    filename: str,
    mime_type: str,
    data: bytes,
    purpose: MediaPurpose,
    settings: Settings,
) -> tuple[str, str, str]:
    """Validate file size, extension, MIME type, and signature bytes.

    Returns (sanitized_filename, safe_extension, sha256_checksum).
    """
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty."
        )

    allowed_map = (
        ALLOWED_PHOTO_TYPES if purpose == MediaPurpose.PROFILE_PHOTO else ALLOWED_DOCUMENT_TYPES
    )
    max_bytes = (
        settings.max_profile_photo_bytes
        if purpose == MediaPurpose.PROFILE_PHOTO
        else settings.max_document_file_bytes
    )

    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )

    normalized_mime = (mime_type or "").split(";")[0].strip().lower()
    if normalized_mime not in allowed_map:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type for this upload purpose.",
        )

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in allowed_map[normalized_mime]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File extension does not match the declared file type.",
        )

    if not _matches_magic_bytes(normalized_mime, data):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File contents do not match the declared file format.",
        )

    checksum = hashlib.sha256(data).hexdigest()
    return safe_name, ext, checksum


class StorageBackend(Protocol):
    backend_name: str

    def save(self, key: str, data: bytes) -> None: ...

    def read(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...


class LocalStorageBackend:
    """Safe filesystem storage backend rooted under STORAGE_LOCAL_ROOT."""

    backend_name = "local"

    def __init__(self, root_dir: str) -> None:
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, key: str) -> Path:
        candidate = (self.root / key).resolve()
        if self.root not in candidate.parents:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid storage key.",
            )
        return candidate

    def save(self, key: str, data: bytes) -> None:
        path = self._resolve_key(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        path = self._resolve_key(key)
        if not path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored file not found.",
            )
        return path.read_bytes()

    def delete(self, key: str) -> None:
        path = self._resolve_key(key)
        if path.is_file():
            path.unlink()


def get_storage_backend(settings: Settings) -> StorageBackend:
    if settings.storage_backend == "s3":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="S3 storage backend is not configured in this environment yet.",
        )
    return LocalStorageBackend(settings.storage_local_root)


def build_storage_key(*, purpose: MediaPurpose, owner_user_id: uuid.UUID, extension: str) -> str:
    return f"{purpose.value.lower()}/{owner_user_id}/{uuid.uuid4().hex}{extension}"


def build_order_storage_key(*, order_id: uuid.UUID, extension: str) -> str:
    """UUID-based private storage key for order/conversation attachments."""
    return f"orders/{order_id}/{uuid.uuid4().hex}{extension}"


async def read_validated_order_attachment(
    *,
    upload: UploadFile,
    settings: Settings,
) -> tuple[bytes, str, str, str, str]:
    """Validate order attachment size, extension, MIME type, and magic bytes.

    Returns (bytes, sanitized_filename, ext, normalized_mime, sha256_checksum).
    """
    max_bytes = settings.max_order_attachment_bytes
    data = await upload.read(max_bytes + 1)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty."
        )
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )

    normalized_mime = (upload.content_type or "").split(";")[0].strip().lower()
    if normalized_mime not in ALLOWED_DOCUMENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type for order attachments.",
        )

    safe_name = sanitize_filename(upload.filename or "attachment")
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_DOCUMENT_TYPES[normalized_mime]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File extension does not match the declared file type.",
        )

    if not _matches_magic_bytes(normalized_mime, data):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File contents do not match the declared file format.",
        )

    checksum = hashlib.sha256(data).hexdigest()
    return data, safe_name, ext, normalized_mime, checksum


async def read_validated_upload(
    *,
    upload: UploadFile,
    purpose: MediaPurpose,
    settings: Settings,
) -> tuple[bytes, str, str, str, str]:
    max_bytes = (
        settings.max_profile_photo_bytes
        if purpose == MediaPurpose.PROFILE_PHOTO
        else settings.max_document_file_bytes
    )
    data = await upload.read(max_bytes + 1)
    safe_name, ext, checksum = validate_upload_bytes(
        filename=upload.filename or "upload",
        mime_type=upload.content_type or "",
        data=data,
        purpose=purpose,
        settings=settings,
    )
    normalized_mime = (upload.content_type or "").split(";")[0].strip().lower()
    return data, safe_name, ext, normalized_mime, checksum
