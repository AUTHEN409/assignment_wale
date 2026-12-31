"""Admin-only vendor profile verification endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_roles, verify_csrf_token
from app.db.session import get_db
from app.models.auth import RoleName
from app.models.notification import NotificationType
from app.models.profile import VendorProfile, VendorProfileStatus
from app.schemas.profile import (
    AdminVendorVerificationListItem,
    AdminVerificationApproveRequest,
    AdminVerificationReasonRequest,
    PaginatedVendorVerificationsResponse,
    VendorProfileResponse,
)
from app.services.notifications import create_notification, send_notification_email_safe
from app.services.profiles import admin_transition_verification

router = APIRouter(prefix="/admin/vendor-verifications", tags=["Admin Verification"])

AdminAuth = Annotated[AuthContext, Depends(require_roles(RoleName.ADMIN.value))]


@router.get(
    "",
    response_model=PaginatedVendorVerificationsResponse,
    summary="List vendor verification requests (paginated, ADMIN only)",
)
def list_vendor_verifications(
    _ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
    status_filter: VendorProfileStatus | None = Query(default=None, alias="status"),  # noqa: B008
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedVendorVerificationsResponse:
    base_query = select(VendorProfile)
    count_query = select(func.count(VendorProfile.id))
    if status_filter is not None:
        base_query = base_query.where(VendorProfile.status == status_filter.value)
        count_query = count_query.where(VendorProfile.status == status_filter.value)

    total = int(db.scalar(count_query) or 0)
    rows = db.scalars(
        base_query.order_by(
            VendorProfile.submitted_at.desc().nullslast(),
            VendorProfile.updated_at.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedVendorVerificationsResponse(
        items=[
            AdminVendorVerificationListItem(
                vendor_profile_id=row.id,
                user_id=row.user_id,
                display_name=row.display_name,
                headline=row.headline,
                status=row.status,
                completion_percentage=row.completion_percentage,
                submitted_at=row.submitted_at,
                updated_at=row.updated_at,
            )
            for row in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


def _get_vendor_for_admin(db: Session, vendor_id: uuid.UUID) -> VendorProfile:
    # Support lookup by vendor_profile_id or user_id safely.
    profile = db.get(VendorProfile, vendor_id)
    if profile is None:
        profile = db.scalar(select(VendorProfile).where(VendorProfile.user_id == vendor_id))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found.",
        )
    return profile


@router.get(
    "/{vendor_id}",
    response_model=VendorProfileResponse,
    summary="Inspect vendor profile details for verification (ADMIN only)",
)
def get_vendor_verification_detail(
    vendor_id: uuid.UUID,
    _ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    profile = _get_vendor_for_admin(db, vendor_id)
    return VendorProfileResponse.model_validate(profile, from_attributes=True)


@router.post(
    "/{vendor_id}/approve",
    response_model=VendorProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Approve and verify a vendor profile (ADMIN only)",
)
def approve_vendor_verification(
    vendor_id: uuid.UUID,
    payload: AdminVerificationApproveRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    profile = _get_vendor_for_admin(db, vendor_id)
    updated = admin_transition_verification(
        db,
        profile=profile,
        reviewer_user_id=ctx.user.id,
        action="APPROVED",
        new_status=VendorProfileStatus.VERIFIED,
        reason=payload.reason,
    )
    create_notification(
        db,
        user_id=updated.user_id,
        notification_type=NotificationType.VERIFICATION_APPROVED,
        title="Vendor profile verified",
        body="Your writer profile has been approved and verified.",
        link_url="/vendor/profile/verification",
        dedupe_key=f"verification:{updated.id}:approved:{updated.updated_at.isoformat()}",
    )
    db.commit()
    send_notification_email_safe(
        db,
        user_id=updated.user_id,
        subject="Your Assignment Wale writer profile is verified",
        body="Congratulations! Your writer profile has been approved.",
        link_url="/vendor/profile/verification",
    )
    return VendorProfileResponse.model_validate(updated, from_attributes=True)


@router.post(
    "/{vendor_id}/reject",
    response_model=VendorProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Reject a vendor profile with mandatory reason (ADMIN only)",
)
def reject_vendor_verification(
    vendor_id: uuid.UUID,
    payload: AdminVerificationReasonRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    profile = _get_vendor_for_admin(db, vendor_id)
    updated = admin_transition_verification(
        db,
        profile=profile,
        reviewer_user_id=ctx.user.id,
        action="REJECTED",
        new_status=VendorProfileStatus.REJECTED,
        reason=payload.reason.strip(),
    )
    create_notification(
        db,
        user_id=updated.user_id,
        notification_type=NotificationType.VERIFICATION_REJECTED,
        title="Vendor verification rejected",
        body="Your verification request was rejected. Review the feedback and resubmit.",
        link_url="/vendor/profile/verification",
        dedupe_key=f"verification:{updated.id}:rejected:{updated.updated_at.isoformat()}",
    )
    db.commit()
    send_notification_email_safe(
        db,
        user_id=updated.user_id,
        subject="Update on your Assignment Wale verification",
        body="Your writer profile verification was rejected. Please review the feedback.",
        link_url="/vendor/profile/verification",
    )
    return VendorProfileResponse.model_validate(updated, from_attributes=True)


@router.post(
    "/{vendor_id}/suspend",
    response_model=VendorProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Suspend a vendor profile with mandatory reason (ADMIN only)",
)
def suspend_vendor_verification(
    vendor_id: uuid.UUID,
    payload: AdminVerificationReasonRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    profile = _get_vendor_for_admin(db, vendor_id)
    updated = admin_transition_verification(
        db,
        profile=profile,
        reviewer_user_id=ctx.user.id,
        action="SUSPENDED",
        new_status=VendorProfileStatus.SUSPENDED,
        reason=payload.reason.strip(),
    )
    return VendorProfileResponse.model_validate(updated, from_attributes=True)


@router.post(
    "/{vendor_id}/reinstate",
    response_model=VendorProfileResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Reinstate a suspended vendor profile (ADMIN only)",
)
def reinstate_vendor_verification(
    vendor_id: uuid.UUID,
    payload: AdminVerificationReasonRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorProfileResponse:
    profile = _get_vendor_for_admin(db, vendor_id)
    updated = admin_transition_verification(
        db,
        profile=profile,
        reviewer_user_id=ctx.user.id,
        action="REINSTATED",
        new_status=VendorProfileStatus.VERIFIED,
        reason=payload.reason.strip(),
    )
    return VendorProfileResponse.model_validate(updated, from_attributes=True)
