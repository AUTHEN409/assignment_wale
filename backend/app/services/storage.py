"""Storage abstraction and secure file upload validation.

Uses LocalStorageBackend in development/tests. Designed to be replaced cleanly
with an AWS S3 backend in production without changing profile services or DB schema.
"""

from __future__ import annotations

import hashlib
import logging
import re
import uuid
from pathlib import Path
from typing import Protocol

from fastapi import HTTPException, UploadFile, status

from app.core.config import Settings
from app.models.profile import MediaPurpose

logger = logging.getLogger("app.storage")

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


class S3StorageBackend:
    """Private AWS S3 storage adapter with KMS/AES256 encryption and presigned downloads.

    Uses IAM task roles / default boto3 credential chain — never static keys in code.
    """

    backend_name = "s3"

    def __init__(
        self,
        *,
        bucket: str,
        region: str = "us-east-1",
        kms_key_id: str | None = None,
        presigned_expire_seconds: int = 300,
        client: object | None = None,
    ) -> None:
        if not bucket or not bucket.strip():
            raise ValueError("AWS_S3_BUCKET must be configured for S3StorageBackend.")
        self.bucket = bucket.strip()
        self.region = region
        self.kms_key_id = kms_key_id.strip() if kms_key_id and kms_key_id.strip() else None
        self.presigned_expire_seconds = presigned_expire_seconds
        self._client = client

    def _get_client(self):  # type: ignore[no-untyped-def]
        if self._client is not None:
            return self._client
        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="boto3 is required for S3 storage backend.",
            ) from exc
        boto_cfg = Config(
            connect_timeout=5,
            read_timeout=15,
            retries={"max_attempts": 2, "mode": "standard"},
        )
        self._client = boto3.client("s3", region_name=self.region, config=boto_cfg)
        return self._client

    @staticmethod
    def _validate_key(key: str) -> str:
        cleaned = key.lstrip("/")
        if (
            not cleaned
            or ".." in cleaned.split("/")
            or "\\" in cleaned
            or "\x00" in cleaned
            or any(ord(ch) < 32 for ch in cleaned)
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid storage key.",
            )
        return cleaned

    def save(self, key: str, data: bytes) -> None:
        safe_key = self._validate_key(key)
        kwargs: dict[str, object] = {
            "Bucket": self.bucket,
            "Key": safe_key,
            "Body": data,
        }
        if self.kms_key_id:
            kwargs["ServerSideEncryption"] = "aws:kms"
            kwargs["SSEKMSKeyId"] = self.kms_key_id
        else:
            kwargs["ServerSideEncryption"] = "AES256"
        try:
            self._get_client().put_object(**kwargs)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("s3_put_object_failed", extra={"event": "s3_put_failed"})
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to save object to S3 storage.",
            ) from exc

    def read(self, key: str) -> bytes:
        safe_key = self._validate_key(key)
        try:
            resp = self._get_client().get_object(Bucket=self.bucket, Key=safe_key)
        except HTTPException:
            raise
        except Exception as exc:
            err_code = getattr(exc, "response", {}).get("Error", {}).get("Code")
            if err_code in {"NoSuchKey", "404"}:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Stored file not found.",
                ) from exc
            logger.error("s3_get_object_failed", extra={"event": "s3_get_failed"})
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to read object from S3 storage.",
            ) from exc
        body = resp["Body"].read()
        return bytes(body)

    def delete(self, key: str) -> None:
        safe_key = self._validate_key(key)
        try:
            self._get_client().delete_object(Bucket=self.bucket, Key=safe_key)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("s3_delete_object_failed", extra={"event": "s3_delete_failed"})
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to delete object from S3 storage.",
            ) from exc

    def generate_presigned_download_url(
        self,
        key: str,
        *,
        filename: str | None = None,
        expires_in: int | None = None,
    ) -> str:
        safe_key = self._validate_key(key)
        ttl = expires_in if expires_in is not None else self.presigned_expire_seconds
        if ttl < 30 or ttl > 3600:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Presigned URL expiration must be between 30 and 3600 seconds.",
            )
        params: dict[str, str] = {"Bucket": self.bucket, "Key": safe_key}
        if filename:
            safe_name = sanitize_filename(filename)
            params["ResponseContentDisposition"] = f'attachment; filename="{safe_name}"'
        try:
            url = self._get_client().generate_presigned_url(
                "get_object",
                Params=params,
                ExpiresIn=ttl,
            )
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("s3_presign_failed", extra={"event": "s3_presign_failed"})
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to generate download URL.",
            ) from exc
        return str(url)


def get_storage_backend(settings: Settings) -> StorageBackend:
    if settings.storage_backend == "s3":
        if not settings.aws_s3_bucket or not settings.aws_s3_bucket.strip():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="S3 storage backend requires AWS_S3_BUCKET to be configured.",
            )
        return S3StorageBackend(
            bucket=settings.aws_s3_bucket,
            region=settings.aws_region,
            kms_key_id=settings.aws_kms_key_id,
            presigned_expire_seconds=settings.aws_s3_presigned_url_expire_seconds,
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
