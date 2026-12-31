"""Vendor profile, education, subjects, languages, portfolio, samples, availability & verification."""  # noqa: E501

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_client_ip, require_roles, verify_csrf_token
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.auth import RoleName
from app.models.profile import (
    DEFAULT_PUBLIC_SECTIONS,
    MediaFile,
    MediaPurpose,
    VendorEducation,
    VendorLanguage,
    VendorPortfolioItem,
    VendorProfile,
    VendorProfileStatus,
    VendorSample,
    VendorSubject,
    VendorVerificationLog,
    VisibilityScope,
)
from app.schemas.profile import (
    ProfileCompletionResponse,
    VendorAvailabilityResponse,
    VendorAvailabilityUpdate,
    VendorEducationCreate,
    VendorEducationResponse,
    VendorEducationUpdate,
    VendorLanguageResponse,
    VendorLanguagesUpdate,
    VendorPortfolioCreate,
    VendorPortfolioResponse,
    VendorPortfolioUpdate,
    VendorProfileCreate,
    VendorProfileResponse,
    VendorProfileUpdate,
    VendorSampleCreate,
    VendorSampleResponse,
    VendorSubjectResponse,
    VendorSubjectsUpdate,
    VendorVerificationLogResponse,
    VendorVerificationStatusResponse,
)
from app.schemas.writers import VendorVisibilityResponse, VendorVisibilityUpdate
from app.services.malware_scanner import scan_upload_or_reject
from app.services.profiles import (
    ensure_vendor_not_suspended,
    get_owned_media_or_404,
    get_vendor_profile_or_404,
    refresh_vendor_completion,
    submit_vendor_for_verification,
)
from app.services.storage import (
    build_storage_key,
    get_storage_backend,
    read_validated_upload,
)

router = APIRouter(prefix="/vendor/profile", tags=["Vendor Profile"])

VendorAuth = Annotated[AuthContext, Depends(require_roles(RoleName.VENDOR.value))]


# ---------------------------------------------------------------------------
# Core Profile
# ---------------------------------------------------------------------------
@router.get("", response_model=VendorProfileResponse, summary="Get authenticated vendor profile")
def get_vendor_profile(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return VendorProfileResponse.model_validate(profile, from_attributes=True)


@router.post(
    "",
    response_model=VendorProfileResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Create vendor profile for the authenticated vendor",
)
def create_vendor_profile(
    payload: VendorProfileCreate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    existing = db.scalar(select(VendorProfile).where(VendorProfile.user_id == ctx.user.id))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor profile already exists.",
        )

    profile = VendorProfile(
        user_id=ctx.user.id,
        status=VendorProfileStatus.INCOMPLETE.value,
        **payload.model_dump(),
    )
    db.add(profile)
    db.flush()
    refresh_vendor_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return VendorProfileResponse.model_validate(profile, from_attributes=True)


@router.patch(
    "",
    response_model=VendorProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Update authenticated vendor profile (cannot modify verification status)",
)
def update_vendor_profile(
    payload: VendorProfileUpdate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    refresh_vendor_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return VendorProfileResponse.model_validate(profile, from_attributes=True)


@router.get(
    "/completion",
    response_model=ProfileCompletionResponse,
    summary="Get backend-calculated vendor profile completion breakdown",
)
def get_vendor_completion(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ProfileCompletionResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    completion = refresh_vendor_completion(db, profile)
    db.commit()
    return completion


@router.post(
    "/photo",
    response_model=VendorProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Upload or replace vendor profile photo",
)
async def upload_vendor_photo(
    request: Request,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: UploadFile = File(...),  # noqa: B008
) -> VendorProfileResponse:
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

    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    data, safe_name, ext, mime_type, checksum = await read_validated_upload(
        upload=file,
        purpose=MediaPurpose.PROFILE_PHOTO,
        settings=settings,
    )
    scan_upload_or_reject(data, settings=settings, category="vendor_profile_photo")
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
    refresh_vendor_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return VendorProfileResponse.model_validate(profile, from_attributes=True)


@router.delete(
    "/photo",
    response_model=VendorProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Remove vendor profile photo reference",
)
def remove_vendor_photo(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    profile.photo_media_id = None
    refresh_vendor_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return VendorProfileResponse.model_validate(profile, from_attributes=True)


# ---------------------------------------------------------------------------
# Verification Workflow (Vendor Side)
# ---------------------------------------------------------------------------
@router.post(
    "/submit-verification",
    response_model=VendorVerificationStatusResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Submit completed vendor profile for admin verification",
)
def submit_verification(
    request: Request,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> VendorVerificationStatusResponse:
    rate_limiter.check(
        f"verify_submit:user:{ctx.user.id}",
        limit=settings.rate_limit_verification_submit_max,
        window_seconds=settings.rate_limit_verification_submit_window_seconds,
    )
    rate_limiter.check(
        f"verify_submit:ip:{get_client_ip(request)}",
        limit=settings.rate_limit_verification_submit_max,
        window_seconds=settings.rate_limit_verification_submit_window_seconds,
    )
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    submit_vendor_for_verification(db, profile)
    return _build_verification_status(db, profile)


@router.get(
    "/verification-status",
    response_model=VendorVerificationStatusResponse,
    summary="View vendor verification status and history",
)
def get_verification_status(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorVerificationStatusResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return _build_verification_status(db, profile)


def _build_verification_status(
    db: Session, profile: VendorProfile
) -> VendorVerificationStatusResponse:
    logs = db.scalars(
        select(VendorVerificationLog)
        .where(VendorVerificationLog.vendor_profile_id == profile.id)
        .order_by(VendorVerificationLog.created_at.desc())
    ).all()
    return VendorVerificationStatusResponse(
        status=profile.status,
        rejection_reason=profile.rejection_reason,
        submitted_at=profile.submitted_at,
        verified_at=profile.verified_at,
        suspended_at=profile.suspended_at,
        completion_percentage=profile.completion_percentage,
        is_complete=profile.is_complete,
        logs=[
            VendorVerificationLogResponse.model_validate(entry, from_attributes=True)
            for entry in logs
        ],
    )


# ---------------------------------------------------------------------------
# Education CRUD
# ---------------------------------------------------------------------------
@router.get("/education", response_model=list[VendorEducationResponse])
def list_education(
    ctx: VendorAuth, db: Annotated[Session, Depends(get_db)]
) -> list[VendorEducationResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return [
        VendorEducationResponse.model_validate(edu, from_attributes=True)
        for edu in profile.educations
    ]


@router.post(
    "/education",
    response_model=VendorEducationResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def create_education(
    payload: VendorEducationCreate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorEducationResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    item = VendorEducation(vendor_profile_id=profile.id, **payload.model_dump())
    db.add(item)
    db.flush()
    db.refresh(profile)
    refresh_vendor_completion(db, profile)
    db.commit()
    db.refresh(item)
    return VendorEducationResponse.model_validate(item, from_attributes=True)


@router.patch(
    "/education/{education_id}",
    response_model=VendorEducationResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def update_education(
    education_id: uuid.UUID,
    payload: VendorEducationUpdate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorEducationResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    item = db.get(VendorEducation, education_id)
    if item is None or item.vendor_profile_id != profile.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Education record not found."
        )
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    if item.currently_studying:
        item.completion_year = None
    elif item.completion_year is not None and item.completion_year < item.start_year:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Completion year cannot be before start year.",
        )
    db.commit()
    db.refresh(item)
    return VendorEducationResponse.model_validate(item, from_attributes=True)


@router.delete(
    "/education/{education_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_token)],
)
def delete_education(
    education_id: uuid.UUID,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    item = db.get(VendorEducation, education_id)
    if item is None or item.vendor_profile_id != profile.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Education record not found."
        )
    db.delete(item)
    db.flush()
    db.refresh(profile)
    refresh_vendor_completion(db, profile)
    db.commit()


# ---------------------------------------------------------------------------
# Subjects & Languages
# ---------------------------------------------------------------------------
@router.get("/subjects", response_model=list[VendorSubjectResponse])
def list_subjects(
    ctx: VendorAuth, db: Annotated[Session, Depends(get_db)]
) -> list[VendorSubjectResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return [VendorSubjectResponse.model_validate(s, from_attributes=True) for s in profile.subjects]


@router.put(
    "/subjects",
    response_model=list[VendorSubjectResponse],
    dependencies=[Depends(verify_csrf_token)],
)
def replace_subjects(
    payload: VendorSubjectsUpdate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[VendorSubjectResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    for existing in list(profile.subjects):
        db.delete(existing)
    db.flush()

    seen: set[str] = set()
    created: list[VendorSubject] = []
    for entry in payload.subjects:
        normalized = entry.subject.strip()
        key = normalized.lower()
        if not normalized or key in seen:
            continue
        seen.add(key)
        row = VendorSubject(
            vendor_profile_id=profile.id,
            subject=normalized,
            category=entry.category.strip() if entry.category else None,
        )
        db.add(row)
        created.append(row)

    db.flush()
    db.refresh(profile)
    refresh_vendor_completion(db, profile)
    db.commit()
    return [VendorSubjectResponse.model_validate(r, from_attributes=True) for r in created]


@router.get("/languages", response_model=list[VendorLanguageResponse])
def list_languages(
    ctx: VendorAuth, db: Annotated[Session, Depends(get_db)]
) -> list[VendorLanguageResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return [
        VendorLanguageResponse.model_validate(lang, from_attributes=True)
        for lang in profile.languages
    ]


@router.put(
    "/languages",
    response_model=list[VendorLanguageResponse],
    dependencies=[Depends(verify_csrf_token)],
)
def replace_languages(
    payload: VendorLanguagesUpdate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[VendorLanguageResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    for existing in list(profile.languages):
        db.delete(existing)
    db.flush()

    seen: set[str] = set()
    created: list[VendorLanguage] = []
    for entry in payload.languages:
        normalized = entry.language.strip()
        key = normalized.lower()
        if not normalized or key in seen:
            continue
        seen.add(key)
        row = VendorLanguage(
            vendor_profile_id=profile.id,
            language=normalized,
            proficiency=entry.proficiency,
        )
        db.add(row)
        created.append(row)

    db.flush()
    db.refresh(profile)
    refresh_vendor_completion(db, profile)
    db.commit()
    return [VendorLanguageResponse.model_validate(r, from_attributes=True) for r in created]


# ---------------------------------------------------------------------------
# Portfolio CRUD
# ---------------------------------------------------------------------------
@router.get("/portfolio", response_model=list[VendorPortfolioResponse])
def list_portfolio(
    ctx: VendorAuth, db: Annotated[Session, Depends(get_db)]
) -> list[VendorPortfolioResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return [
        VendorPortfolioResponse.model_validate(p, from_attributes=True)
        for p in profile.portfolio_items
    ]


@router.post(
    "/portfolio",
    response_model=VendorPortfolioResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def create_portfolio_item(
    payload: VendorPortfolioCreate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorPortfolioResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    if payload.media_file_id is not None:
        get_owned_media_or_404(
            db,
            media_id=payload.media_file_id,
            owner_user_id=ctx.user.id,
            allowed_purposes={MediaPurpose.PORTFOLIO.value},
        )
    item = VendorPortfolioItem(vendor_profile_id=profile.id, **payload.model_dump())
    db.add(item)
    db.flush()
    db.refresh(profile)
    refresh_vendor_completion(db, profile)
    db.commit()
    db.refresh(item)
    return VendorPortfolioResponse.model_validate(item, from_attributes=True)


@router.patch(
    "/portfolio/{item_id}",
    response_model=VendorPortfolioResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def update_portfolio_item(
    item_id: uuid.UUID,
    payload: VendorPortfolioUpdate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorPortfolioResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    item = db.get(VendorPortfolioItem, item_id)
    if item is None or item.vendor_profile_id != profile.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio item not found."
        )
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("media_file_id") is not None:
        get_owned_media_or_404(
            db,
            media_id=updates["media_file_id"],
            owner_user_id=ctx.user.id,
            allowed_purposes={MediaPurpose.PORTFOLIO.value},
        )
    for field, value in updates.items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return VendorPortfolioResponse.model_validate(item, from_attributes=True)


@router.delete(
    "/portfolio/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_token)],
)
def delete_portfolio_item(
    item_id: uuid.UUID,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    item = db.get(VendorPortfolioItem, item_id)
    if item is None or item.vendor_profile_id != profile.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio item not found."
        )
    db.delete(item)
    db.flush()
    db.refresh(profile)
    refresh_vendor_completion(db, profile)
    db.commit()


# ---------------------------------------------------------------------------
# Samples CRUD
# ---------------------------------------------------------------------------
@router.get("/samples", response_model=list[VendorSampleResponse])
def list_samples(
    ctx: VendorAuth, db: Annotated[Session, Depends(get_db)]
) -> list[VendorSampleResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return [VendorSampleResponse.model_validate(s, from_attributes=True) for s in profile.samples]


@router.post(
    "/samples",
    response_model=VendorSampleResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def create_sample(
    payload: VendorSampleCreate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorSampleResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    if payload.media_file_id is not None:
        get_owned_media_or_404(
            db,
            media_id=payload.media_file_id,
            owner_user_id=ctx.user.id,
            allowed_purposes={MediaPurpose.SAMPLE.value},
        )
    sample = VendorSample(vendor_profile_id=profile.id, **payload.model_dump())
    db.add(sample)
    db.flush()
    db.refresh(profile)
    refresh_vendor_completion(db, profile)
    db.commit()
    db.refresh(sample)
    return VendorSampleResponse.model_validate(sample, from_attributes=True)


@router.delete(
    "/samples/{sample_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_token)],
)
def delete_sample(
    sample_id: uuid.UUID,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    sample = db.get(VendorSample, sample_id)
    if sample is None or sample.vendor_profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sample not found.")
    db.delete(sample)
    db.flush()
    db.refresh(profile)
    refresh_vendor_completion(db, profile)
    db.commit()


# ---------------------------------------------------------------------------
# Availability
# ---------------------------------------------------------------------------
@router.get("/availability", response_model=VendorAvailabilityResponse)
def get_availability(
    ctx: VendorAuth, db: Annotated[Session, Depends(get_db)]
) -> VendorAvailabilityResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return VendorAvailabilityResponse(
        is_available=profile.is_available,
        weekly_availability=profile.weekly_availability or {},
        preferred_working_hours=profile.preferred_working_hours,
        timezone=profile.timezone,
        max_workload_preference=profile.max_workload_preference,
    )


@router.put(
    "/availability",
    response_model=VendorAvailabilityResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def update_availability(
    payload: VendorAvailabilityUpdate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorAvailabilityResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    for field, value in payload.model_dump().items():
        setattr(profile, field, value)
    refresh_vendor_completion(db, profile)
    db.commit()
    db.refresh(profile)
    return VendorAvailabilityResponse(
        is_available=profile.is_available,
        weekly_availability=profile.weekly_availability or {},
        preferred_working_hours=profile.preferred_working_hours,
        timezone=profile.timezone,
        max_workload_preference=profile.max_workload_preference,
    )


# ---------------------------------------------------------------------------
# Marketplace Visibility Settings
# ---------------------------------------------------------------------------
def _build_visibility_response(profile: VendorProfile) -> VendorVisibilityResponse:
    sections = dict(DEFAULT_PUBLIC_SECTIONS)
    if isinstance(profile.public_sections, dict):
        for key in DEFAULT_PUBLIC_SECTIONS:
            if key in profile.public_sections:
                sections[key] = bool(profile.public_sections[key])
    return VendorVisibilityResponse(
        is_publicly_visible=profile.is_publicly_visible,
        public_sections=sections,
        portfolio_items=[
            {"id": str(item.id), "title": item.title, "visibility": item.visibility}
            for item in profile.portfolio_items
        ],
        samples=[
            {
                "id": str(sample.id),
                "title": sample.title,
                "sample_type": sample.sample_type,
                "visibility": sample.visibility,
            }
            for sample in profile.samples
        ],
    )


@router.get("/visibility", response_model=VendorVisibilityResponse)
def get_visibility_settings(
    ctx: VendorAuth, db: Annotated[Session, Depends(get_db)]
) -> VendorVisibilityResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    return _build_visibility_response(profile)


@router.put(
    "/visibility",
    response_model=VendorVisibilityResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def update_visibility_settings(
    payload: VendorVisibilityUpdate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorVisibilityResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)

    if payload.is_publicly_visible is not None:
        profile.is_publicly_visible = payload.is_publicly_visible

    if payload.public_sections is not None:
        merged = dict(DEFAULT_PUBLIC_SECTIONS)
        if isinstance(profile.public_sections, dict):
            for key in DEFAULT_PUBLIC_SECTIONS:
                if key in profile.public_sections:
                    merged[key] = bool(profile.public_sections[key])
        for key, value in payload.public_sections.items():
            if key in DEFAULT_PUBLIC_SECTIONS:
                merged[key] = bool(value)
        profile.public_sections = merged

    # Enforce strict ownership on per-item portfolio & sample visibility overrides.
    for override in payload.portfolio_visibility:
        item = db.get(VendorPortfolioItem, override.id)
        if item is None or item.vendor_profile_id != profile.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio item not found."
            )
        item.visibility = override.visibility
        if item.media_file_id is not None:
            media = db.get(MediaFile, item.media_file_id)
            if media is not None and media.owner_user_id == ctx.user.id:
                media.visibility = override.visibility

    for override in payload.sample_visibility:
        sample = db.get(VendorSample, override.id)
        if sample is None or sample.vendor_profile_id != profile.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Sample not found."
            )
        sample.visibility = override.visibility
        if sample.media_file_id is not None:
            media = db.get(MediaFile, sample.media_file_id)
            if media is not None and media.owner_user_id == ctx.user.id:
                media.visibility = override.visibility

    db.commit()
    db.refresh(profile)
    return _build_visibility_response(profile)
