"""Client profile management REST API endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_client_ip, require_roles, verify_csrf_token
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.auth import RoleName
from app.models.profile import ClientProfile, MediaFile, MediaPurpose, VisibilityScope
from app.schemas.profile import (
    ClientProfileCreate,
    ClientProfileResponse,
    ClientProfileUpdate,
    ProfileCompletionResponse,
)
from app.services.malware_scanner import scan_upload_or_reject
from app.services.profiles import get_client_profile_or_404, refresh_client_completion
from app.services.storage import (
    build_storage_key,
    get_storage_backend,
    read_validated_upload,
)

router = APIRouter(prefix="/client/profile", tags=["Client Profile"])

ClientAuth = Annotated[AuthContext, Depends(require_roles(RoleName.CLIENT.value))]


@router.get("", response_model=ClientProfileResponse, summary="Get authenticated client profile")
def get_client_profile(
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientProfileResponse:
    profile = get_client_profile_or_404(db, ctx.user.id)
    return ClientProfileResponse.model_validate(profile, from_attributes=True)


@router.post(
    "",
    response_model=ClientProfileResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Create client profile for the authenticated user",
)
def create_client_profile(
    payload: ClientProfileCreate,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientProfileResponse:
    existing = db.scalar(select(ClientProfile).where(ClientProfile.user_id == ctx.user.id))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Client profile already exists.",
        )

    profile = ClientProfile(
        user_id=ctx.user.id,
        **payload.model_dump(),
    )
    db.add(profile)
    db.flush()
    refresh_client_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return ClientProfileResponse.model_validate(profile, from_attributes=True)


@router.patch(
    "",
    response_model=ClientProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Update authenticated client profile",
)
def update_client_profile(
    payload: ClientProfileUpdate,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientProfileResponse:
    profile = get_client_profile_or_404(db, ctx.user.id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    refresh_client_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return ClientProfileResponse.model_validate(profile, from_attributes=True)


@router.get(
    "/completion",
    response_model=ProfileCompletionResponse,
    summary="Get backend-calculated client profile completion breakdown",
)
def get_client_completion(
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ProfileCompletionResponse:
    profile = get_client_profile_or_404(db, ctx.user.id)
    completion = refresh_client_completion(db, profile)
    db.commit()
    return completion


@router.post(
    "/photo",
    response_model=ClientProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Upload or replace client profile photo",
)
async def upload_client_photo(
    request: Request,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: UploadFile = File(...),  # noqa: B008
) -> ClientProfileResponse:
    rate_limiter.check(
        f"media_upload:user:{ctx.user.id}",
        limit=settings.rate_limit_media_upload_max,
        window_seconds=settings.rate_limit_media_upload_window_seconds,
    )
    rate_limiter.check(
        f"media_upload:ip:{get_client_ip(request)}",
        limit=settings.rate_limit_media_upload_max,
        window_seconds=settings.rate_limit_media_upload_window_seconds,
    )

    profile = get_client_profile_or_404(db, ctx.user.id)
    data, safe_name, ext, mime_type, checksum = await read_validated_upload(
        upload=file,
        purpose=MediaPurpose.PROFILE_PHOTO,
        settings=settings,
    )
    scan_upload_or_reject(data, settings=settings, category="client_profile_photo")
    storage = get_storage_backend(settings)
    key = build_storage_key(
        purpose=MediaPurpose.PROFILE_PHOTO,
        owner_user_id=ctx.user.id,
        extension=ext,
    )
    storage.save(key, data)

    media = MediaFile(
        owner_user_id=ctx.user.id,
        storage_backend=storage.backend_name,
        storage_key=key,
        original_filename=safe_name,
        mime_type=mime_type,
        file_size_bytes=len(data),
        sha256_checksum=checksum,
        purpose=MediaPurpose.PROFILE_PHOTO.value,
        visibility=VisibilityScope.PRIVATE.value,
    )
    db.add(media)
    db.flush()
    profile.photo_media_id = media.id
    refresh_client_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return ClientProfileResponse.model_validate(profile, from_attributes=True)


@router.delete(
    "/photo",
    response_model=ClientProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Remove client profile photo reference",
)
def remove_client_photo(
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientProfileResponse:
    profile = get_client_profile_or_404(db, ctx.user.id)
    profile.photo_media_id = None
    refresh_client_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return ClientProfileResponse.model_validate(profile, from_attributes=True)
