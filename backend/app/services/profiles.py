"""Business logic for Client & Vendor profiles, media ownership, and verification workflow."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile import (
    ClientProfile,
    MediaFile,
    MediaPurpose,
    VendorProfile,
    VendorProfileStatus,
    VendorVerificationLog,
)
from app.schemas.profile import (
    CompletionSectionSchema,
    ProfileCompletionResponse,
)
from app.services.profile_completion import (
    compute_client_completion,
    compute_vendor_completion,
)


def utc_now() -> datetime:
    return datetime.now(UTC)


def refresh_client_completion(db: Session, profile: ClientProfile) -> ProfileCompletionResponse:
    result = compute_client_completion(profile)
    profile.completion_percentage = result.percentage
    profile.is_complete = result.is_complete
    db.flush()
    return ProfileCompletionResponse(
        percentage=result.percentage,
        is_complete=result.is_complete,
        sections=[CompletionSectionSchema(**s.__dict__) for s in result.sections],
        missing_sections=[CompletionSectionSchema(**s.__dict__) for s in result.missing_sections],
    )


def refresh_vendor_completion(db: Session, profile: VendorProfile) -> ProfileCompletionResponse:
    result = compute_vendor_completion(profile)
    profile.completion_percentage = result.percentage
    profile.is_complete = result.is_complete
    # Keep DRAFT/INCOMPLETE aligned when not yet in verification/terminal states.
    if profile.status in {VendorProfileStatus.DRAFT.value, VendorProfileStatus.INCOMPLETE.value}:
        profile.status = (
            VendorProfileStatus.DRAFT.value
            if result.is_complete
            else VendorProfileStatus.INCOMPLETE.value
        )
    db.flush()
    return ProfileCompletionResponse(
        percentage=result.percentage,
        is_complete=result.is_complete,
        sections=[CompletionSectionSchema(**s.__dict__) for s in result.sections],
        missing_sections=[CompletionSectionSchema(**s.__dict__) for s in result.missing_sections],
    )


def get_owned_media_or_404(
    db: Session,
    *,
    media_id: uuid.UUID,
    owner_user_id: uuid.UUID,
    allowed_purposes: set[str] | None = None,
) -> MediaFile:
    media = db.get(MediaFile, media_id)
    if media is None or media.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file not found.")
    if media.owner_user_id != owner_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not own this media file.",
        )
    if allowed_purposes and media.purpose not in allowed_purposes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Media file purpose does not match this resource.",
        )
    return media


def get_client_profile_or_404(db: Session, user_id: uuid.UUID) -> ClientProfile:
    profile = db.scalar(select(ClientProfile).where(ClientProfile.user_id == user_id))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Client profile not found.",
        )
    return profile


def get_vendor_profile_or_404(db: Session, user_id: uuid.UUID) -> VendorProfile:
    profile = db.scalar(select(VendorProfile).where(VendorProfile.user_id == user_id))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found.",
        )
    return profile


def ensure_vendor_not_suspended(profile: VendorProfile) -> None:
    if profile.status == VendorProfileStatus.SUSPENDED.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Suspended vendor profiles cannot perform verification-sensitive operations.",
        )


def log_verification_action(
    db: Session,
    *,
    profile: VendorProfile,
    reviewer_user_id: uuid.UUID | None,
    action: str,
    previous_status: str,
    new_status: str,
    reason: str | None = None,
) -> None:
    db.add(
        VendorVerificationLog(
            vendor_profile_id=profile.id,
            reviewer_user_id=reviewer_user_id,
            action=action,
            previous_status=previous_status,
            new_status=new_status,
            reason=reason,
        )
    )


def submit_vendor_for_verification(db: Session, profile: VendorProfile) -> VendorProfile:
    ensure_vendor_not_suspended(profile)
    completion = refresh_vendor_completion(db, profile)
    if not completion.is_complete:
        missing = ", ".join(s.label for s in completion.missing_sections)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Profile must be complete before verification. Missing: {missing}",
        )
    if profile.status == VendorProfileStatus.VERIFIED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor profile is already verified.",
        )
    if profile.status in {
        VendorProfileStatus.SUBMITTED.value,
        VendorProfileStatus.UNDER_REVIEW.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor profile is already awaiting review.",
        )

    previous = profile.status
    profile.status = VendorProfileStatus.SUBMITTED.value
    profile.submitted_at = utc_now()
    profile.rejection_reason = None
    log_verification_action(
        db,
        profile=profile,
        reviewer_user_id=None,
        action="SUBMITTED_FOR_VERIFICATION",
        previous_status=previous,
        new_status=profile.status,
    )
    db.commit()
    db.refresh(profile)
    return profile


def admin_transition_verification(
    db: Session,
    *,
    profile: VendorProfile,
    reviewer_user_id: uuid.UUID,
    action: str,
    new_status: VendorProfileStatus,
    reason: str | None = None,
) -> VendorProfile:
    now = utc_now()
    previous = profile.status
    profile.status = new_status.value

    if new_status == VendorProfileStatus.VERIFIED:
        profile.verified_at = now
        profile.rejection_reason = None
        profile.suspended_at = None
    elif new_status == VendorProfileStatus.REJECTED:
        profile.rejection_reason = reason
    elif new_status == VendorProfileStatus.SUSPENDED:
        profile.suspended_at = now
        profile.rejection_reason = reason

    log_verification_action(
        db,
        profile=profile,
        reviewer_user_id=reviewer_user_id,
        action=action,
        previous_status=previous,
        new_status=new_status.value,
        reason=reason,
    )
    db.commit()
    db.refresh(profile)
    return profile


def validate_photo_media(
    db: Session, *, media_id: uuid.UUID, owner_user_id: uuid.UUID
) -> MediaFile:
    return get_owned_media_or_404(
        db,
        media_id=media_id,
        owner_user_id=owner_user_id,
        allowed_purposes={MediaPurpose.PROFILE_PHOTO.value},
    )
