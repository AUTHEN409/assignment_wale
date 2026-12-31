"""Secure authenticated media upload, private retrieval, and deletion endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi import status as http_status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_client_ip, get_current_auth_context, verify_csrf_token
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.auth import RoleName
from app.models.profile import (
    ClientProfile,
    MediaFile,
    MediaPurpose,
    VendorPortfolioItem,
    VendorProfile,
    VendorSample,
    VisibilityScope,
)
from app.schemas.profile import MediaFileResponse
from app.services.malware_scanner import scan_upload_or_reject
from app.services.storage import (
    build_storage_key,
    get_storage_backend,
    read_validated_upload,
)

router = APIRouter(prefix="/media", tags=["Media"])


@router.post(
    "/upload",
    response_model=MediaFileResponse,
    status_code=http_status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Upload a validated media file into external storage",
)
async def upload_media(
    request: Request,
    ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: UploadFile = File(...),  # noqa: B008
    purpose: MediaPurpose = Form(...),  # noqa: B008
    visibility: VisibilityScope = Form(VisibilityScope.PRIVATE),  # noqa: B008
) -> MediaFileResponse:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"media_upload:user:{ctx.user.id}",
        limit=settings.rate_limit_media_upload_max,
        window_seconds=settings.rate_limit_media_upload_window_seconds,
    )
    rate_limiter.check(
        f"media_upload:ip:{ip}",
        limit=settings.rate_limit_media_upload_max,
        window_seconds=settings.rate_limit_media_upload_window_seconds,
    )

    data, safe_name, ext, mime_type, checksum = await read_validated_upload(
        upload=file,
        purpose=purpose,
        settings=settings,
    )
    scan_upload_or_reject(data, settings=settings, category=purpose.value)
    storage = get_storage_backend(settings)
    storage_key = build_storage_key(
        purpose=purpose,
        owner_user_id=ctx.user.id,
        extension=ext,
    )
    storage.save(storage_key, data)

    media = MediaFile(
        owner_user_id=ctx.user.id,
        storage_backend=storage.backend_name,
        storage_key=storage_key,
        original_filename=safe_name,
        mime_type=mime_type,
        file_size_bytes=len(data),
        sha256_checksum=checksum,
        purpose=purpose.value,
        visibility=visibility.value,
    )
    db.add(media)
    db.commit()
    db.refresh(media)
    return MediaFileResponse.model_validate(media, from_attributes=True)


@router.get(
    "/{media_id}/content",
    summary="Retrieve uploaded media file with ownership/visibility enforcement",
)
def get_media_content(
    media_id: uuid.UUID,
    ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    media = db.get(MediaFile, media_id)
    if media is None or media.deleted_at is not None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Media file not found.",
        )

    is_owner = media.owner_user_id == ctx.user.id
    is_admin = RoleName.ADMIN.value in ctx.roles
    is_public = media.visibility == VisibilityScope.PUBLIC.value

    # Private files are strictly restricted to owner or ADMIN.
    if not (is_owner or is_admin or is_public):
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this file.",
        )

    storage = get_storage_backend(settings)
    content = storage.read(media.storage_key)
    return Response(
        content=content,
        media_type=media.mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'inline; filename="{media.original_filename}"',
            "Cache-Control": "private, max-age=300" if not is_public else "public, max-age=300",
        },
    )


@router.delete(
    "/{media_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_token)],
    summary="Delete an owned media file and clear references",
)
def delete_media(
    media_id: uuid.UUID,
    ctx: Annotated[AuthContext, Depends(get_current_auth_context)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    media = db.get(MediaFile, media_id)
    if media is None or media.deleted_at is not None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Media file not found.",
        )
    if media.owner_user_id != ctx.user.id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="You do not own this media file.",
        )

    # Detach references cleanly without deleting user profiles.
    for cp in db.scalars(select(ClientProfile).where(ClientProfile.photo_media_id == media_id)):
        cp.photo_media_id = None
    for vp in db.scalars(select(VendorProfile).where(VendorProfile.photo_media_id == media_id)):
        vp.photo_media_id = None
    for item in db.scalars(
        select(VendorPortfolioItem).where(VendorPortfolioItem.media_file_id == media_id)
    ):
        item.media_file_id = None
    for sample in db.scalars(select(VendorSample).where(VendorSample.media_file_id == media_id)):
        sample.media_file_id = None

    media.deleted_at = datetime.now(UTC)
    db.commit()

    storage = get_storage_backend(settings)
    storage.delete(media.storage_key)
