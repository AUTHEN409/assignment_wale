"""Phase 12 Admin Control Center & Platform Operations endpoints.

Strict RBAC:
- All /admin/* endpoints require ADMIN role + CSRF on mutations.
- Administrators cannot deactivate their own account.
- AdminAuditEvent is append-only (no edit/delete routes exist).
- PlatformSetting stores only allowlisted non-secret operational config.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    get_current_auth_context,
    get_optional_auth_context,
    require_roles,
    verify_csrf_token,
)
from app.core.metrics import metrics_collector
from app.db.session import get_db
from app.models.accounting import ManualRefund, RefundStatus
from app.models.admin_ops import (
    AdminAuditEvent,
    ModerationReport,
    ModerationStatus,
    PlatformAnnouncement,
    PlatformSetting,
)
from app.models.auth import RoleName, User, UserRole
from app.models.manual_payment import ManualPayment, ManualPaymentStatus
from app.models.order import Order, OrderStatus
from app.models.profile import (
    ClientProfile,
    MediaFile,
    VendorPortfolioItem,
    VendorProfile,
    VendorProfileStatus,
    VisibilityScope,
)
from app.models.review import OrderReview
from app.schemas.admin_ops import (
    AdminAuditEventResponse,
    AdminClientDirectoryItem,
    AdminOverviewResponse,
    AdminUserListItem,
    AdminUserListResponse,
    AdminUserStatusUpdateRequest,
    ModerationReportCreateRequest,
    ModerationReportResponse,
    ModerationReportReviewRequest,
    PlatformAnnouncementCreateRequest,
    PlatformAnnouncementResponse,
    PlatformSettingResponse,
    PlatformSettingUpdateRequest,
)

router = APIRouter(tags=["Admin Control Center"])

AdminAuth = Annotated[AuthContext, Depends(require_roles(RoleName.ADMIN.value))]
AnyAuth = Annotated[AuthContext, Depends(get_current_auth_context)]
OptionalAuth = Annotated[AuthContext | None, Depends(get_optional_auth_context)]
DbSession = Annotated[Session, Depends(get_db)]

ALLOWED_SETTING_KEYS: frozenset[str] = frozenset(
    {
        "maintenance_mode",
        "notifications_config",
        "feature_flags",
        "support_contact",
    }
)


def record_admin_audit(
    db: Session,
    *,
    actor_user_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    outcome: str = "SUCCESS",
    reason: str | None = None,
    metadata_json: dict | None = None,
) -> None:
    db.add(
        AdminAuditEvent(
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            outcome=outcome,
            reason=reason,
            metadata_json=metadata_json,
        )
    )


# ---------------------------------------------------------------------------
# Unified Admin Overview Dashboard
# ---------------------------------------------------------------------------


@router.get("/admin/metrics", summary="Protected operational metrics (ADMIN only)")
def get_admin_metrics(_ctx: AdminAuth) -> dict:
    return metrics_collector.snapshot()


@router.get("/admin/overview", response_model=AdminOverviewResponse)
def get_admin_overview(
    _ctx: AdminAuth,
    db: DbSession,
) -> AdminOverviewResponse:
    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    active_users = int(
        db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0
    )
    suspended_users = total_users - active_users
    total_clients = int(
        db.scalar(
            select(func.count(func.distinct(UserRole.user_id))).where(
                UserRole.role == RoleName.CLIENT.value
            )
        )
        or 0
    )
    total_vendors = int(
        db.scalar(
            select(func.count(func.distinct(UserRole.user_id))).where(
                UserRole.role == RoleName.VENDOR.value
            )
        )
        or 0
    )
    pending_verifications = int(
        db.scalar(
            select(func.count(VendorProfile.id)).where(
                VendorProfile.status.in_(
                    [
                        VendorProfileStatus.SUBMITTED.value,
                        VendorProfileStatus.UNDER_REVIEW.value,
                    ]
                )
            )
        )
        or 0
    )
    total_orders = int(db.scalar(select(func.count(Order.id))) or 0)
    pending_orders = int(
        db.scalar(
            select(func.count(Order.id)).where(
                Order.status.in_(
                    [OrderStatus.CONFIRMED.value, OrderStatus.AWAITING_MATERIAL.value]
                )
            )
        )
        or 0
    )
    completed_orders = int(
        db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.COMPLETED.value))
        or 0
    )
    cancelled_orders = int(
        db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.CANCELLED.value))
        or 0
    )
    disputed_orders = int(
        db.scalar(select(func.count(Order.id)).where(Order.status == OrderStatus.DISPUTED.value))
        or 0
    )
    active_orders = max(0, total_orders - completed_orders - cancelled_orders)

    pending_payments = int(
        db.scalar(
            select(func.count(ManualPayment.id)).where(
                ManualPayment.status.in_(
                    [
                        ManualPaymentStatus.SUBMITTED.value,
                        ManualPaymentStatus.UNDER_REVIEW.value,
                    ]
                )
            )
        )
        or 0
    )
    pending_refunds = int(
        db.scalar(
            select(func.count(ManualRefund.id)).where(
                ManualRefund.status.in_(
                    [RefundStatus.REQUESTED.value, RefundStatus.APPROVED.value]
                )
            )
        )
        or 0
    )
    open_reports = int(
        db.scalar(
            select(func.count(ModerationReport.id)).where(
                ModerationReport.status.in_(
                    [ModerationStatus.OPEN.value, ModerationStatus.UNDER_REVIEW.value]
                )
            )
        )
        or 0
    )
    recent_events = list(
        db.scalars(
            select(AdminAuditEvent).order_by(AdminAuditEvent.created_at.desc()).limit(10)
        )
    )
    return AdminOverviewResponse(
        total_users=total_users,
        active_users=active_users,
        suspended_users=suspended_users,
        total_clients=total_clients,
        total_vendors=total_vendors,
        pending_vendor_verifications=pending_verifications,
        total_orders=total_orders,
        pending_orders=pending_orders,
        active_orders=active_orders,
        completed_orders=completed_orders,
        cancelled_orders=cancelled_orders,
        disputed_orders=disputed_orders,
        pending_payments=pending_payments,
        pending_refunds=pending_refunds,
        open_moderation_reports=open_reports,
        recent_admin_activity=[AdminAuditEventResponse.model_validate(e) for e in recent_events],
    )


# ---------------------------------------------------------------------------
# User Management & Client Directory
# ---------------------------------------------------------------------------


@router.get("/admin/users", response_model=AdminUserListResponse)
def list_admin_users(
    _ctx: AdminAuth,
    db: DbSession,
    search: str | None = Query(default=None, max_length=120),
    role: str | None = Query(default=None, max_length=24),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> AdminUserListResponse:
    stmt = select(User)
    count_stmt = select(func.count(func.distinct(User.id)))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        cond = or_(User.email.ilike(pattern), User.full_name.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
        count_stmt = count_stmt.where(User.is_active.is_(is_active))
    if role and role.strip():
        norm_role = role.strip().upper()
        stmt = stmt.join(UserRole, UserRole.user_id == User.id).where(UserRole.role == norm_role)
        count_stmt = count_stmt.join(UserRole, UserRole.user_id == User.id).where(
            UserRole.role == norm_role
        )

    total = int(db.scalar(count_stmt) or 0)
    users = list(
        db.scalars(
            stmt.distinct()
            .order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    user_ids = [u.id for u in users]
    role_map: dict[uuid.UUID, list[str]] = {uid: [] for uid in user_ids}
    if user_ids:
        for ur in db.scalars(select(UserRole).where(UserRole.user_id.in_(user_ids))):
            role_map[ur.user_id].append(ur.role)

    return AdminUserListResponse(
        items=[
            AdminUserListItem(
                id=u.id,
                email=u.email,
                full_name=u.full_name,
                roles=sorted(role_map.get(u.id, [])),
                is_active=u.is_active,
                is_email_verified=u.is_email_verified,
                created_at=u.created_at,
            )
            for u in users
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch(
    "/admin/users/{user_id}/status",
    response_model=AdminUserListItem,
    dependencies=[Depends(verify_csrf_token)],
)
def update_admin_user_status(
    user_id: uuid.UUID,
    payload: AdminUserStatusUpdateRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> AdminUserListItem:
    if user_id == ctx.user.id and not payload.is_active:
        record_admin_audit(
            db,
            actor_user_id=ctx.user.id,
            action="USER_SELF_DEACTIVATE_BLOCKED",
            entity_type="USER",
            entity_id=str(user_id),
            outcome="DENIED",
            reason=payload.reason.strip(),
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account.",
        )

    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if not payload.is_active and target.is_active:
        target_is_admin = (
            db.scalar(
                select(UserRole.id).where(
                    UserRole.user_id == target.id,
                    UserRole.role == RoleName.ADMIN.value,
                )
            )
            is not None
        )
        if target_is_admin:
            # Lock active ADMIN rows on PostgreSQL to serialize concurrent suspensions.
            admin_stmt = (
                select(User.id)
                .join(UserRole, UserRole.user_id == User.id)
                .where(
                    UserRole.role == RoleName.ADMIN.value,
                    User.is_active.is_(True),
                )
            )
            if db.bind is not None and db.bind.dialect.name == "postgresql":
                admin_stmt = admin_stmt.with_for_update()
            active_admin_ids = list(db.scalars(admin_stmt))
            if len(active_admin_ids) <= 1:
                record_admin_audit(
                    db,
                    actor_user_id=ctx.user.id,
                    action="LAST_ADMIN_DEACTIVATE_BLOCKED",
                    entity_type="USER",
                    entity_id=str(user_id),
                    outcome="DENIED",
                    reason=payload.reason.strip(),
                )
                db.commit()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot suspend or deactivate the last active administrator.",
                )

    target.is_active = payload.is_active
    action = "USER_ACTIVATED" if payload.is_active else "USER_SUSPENDED"
    record_admin_audit(
        db,
        actor_user_id=ctx.user.id,
        action=action,
        entity_type="USER",
        entity_id=str(target.id),
        reason=payload.reason.strip(),
    )
    db.commit()
    roles = sorted(
        list(db.scalars(select(UserRole.role).where(UserRole.user_id == target.id)))
    )
    return AdminUserListItem(
        id=target.id,
        email=target.email,
        full_name=target.full_name,
        roles=roles,
        is_active=target.is_active,
        is_email_verified=target.is_email_verified,
        created_at=target.created_at,
    )


@router.get("/admin/clients", response_model=list[AdminClientDirectoryItem])
def list_admin_clients(
    _ctx: AdminAuth,
    db: DbSession,
    search: str | None = Query(default=None, max_length=120),
) -> list[AdminClientDirectoryItem]:
    stmt = (
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .where(UserRole.role == RoleName.CLIENT.value)
        .order_by(User.created_at.desc())
        .limit(100)
    )
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
    users = list(db.scalars(stmt))
    user_ids = [u.id for u in users]
    profiles: dict[uuid.UUID, ClientProfile] = {}
    order_counts: dict[uuid.UUID, int] = {}
    if user_ids:
        for cp in db.scalars(
            select(ClientProfile).where(ClientProfile.user_id.in_(user_ids))
        ):
            profiles[cp.user_id] = cp
        for uid, cnt in db.execute(
            select(Order.client_user_id, func.count(Order.id))
            .where(Order.client_user_id.in_(user_ids))
            .group_by(Order.client_user_id)
        ).all():
            order_counts[uid] = int(cnt)
    return [
        AdminClientDirectoryItem(
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            is_active=u.is_active,
            city=profiles[u.id].city if u.id in profiles else None,
            state=profiles[u.id].state if u.id in profiles else None,
            completion_percentage=profiles[u.id].completion_percentage if u.id in profiles else 0,
            order_count=order_counts.get(u.id, 0),
            created_at=u.created_at,
        )
        for u in users
    ]


# ---------------------------------------------------------------------------
# Content Moderation & Reports
# ---------------------------------------------------------------------------


@router.post(
    "/reports",
    response_model=ModerationReportResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def submit_moderation_report(
    payload: ModerationReportCreateRequest,
    ctx: AnyAuth,
    db: DbSession,
) -> ModerationReportResponse:
    report = ModerationReport(
        reporter_user_id=ctx.user.id,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id.strip(),
        reason=payload.reason.strip(),
        description=payload.description.strip() if payload.description else None,
        status=ModerationStatus.OPEN.value,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return ModerationReportResponse.model_validate(report)


@router.get("/admin/moderation/reports", response_model=list[ModerationReportResponse])
def list_admin_moderation_reports(
    _ctx: AdminAuth,
    db: DbSession,
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[ModerationReportResponse]:
    stmt = select(ModerationReport).order_by(ModerationReport.created_at.desc()).limit(200)
    if status_filter and status_filter.strip():
        stmt = stmt.where(ModerationReport.status == status_filter.strip().upper())
    rows = list(db.scalars(stmt))
    return [ModerationReportResponse.model_validate(r) for r in rows]


@router.post(
    "/admin/moderation/reports/{report_id}/review",
    response_model=ModerationReportResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def review_admin_moderation_report(
    report_id: uuid.UUID,
    payload: ModerationReportReviewRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> ModerationReportResponse:
    report = db.get(ModerationReport, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    report.status = payload.status
    report.action_taken = payload.action_taken.strip() if payload.action_taken else None
    report.admin_notes = payload.admin_notes.strip()
    report.reviewed_by_user_id = ctx.user.id
    report.reviewed_at = datetime.now(UTC)

    # Non-destructive moderation: hide portfolio/media visibility rather than hard-deleting.
    if payload.action_taken == "HIDE_CONTENT":
        try:
            target_uuid = uuid.UUID(report.entity_id)
            if report.entity_type == "PORTFOLIO_ITEM":
                item = db.get(VendorPortfolioItem, target_uuid)
                if item is not None:
                    item.visibility = VisibilityScope.PRIVATE.value
            elif report.entity_type == "MEDIA_FILE":
                media = db.get(MediaFile, target_uuid)
                if media is not None:
                    media.visibility = VisibilityScope.PRIVATE.value
            elif report.entity_type == "ORDER_REVIEW":
                rev = db.get(OrderReview, target_uuid)
                if rev is not None:
                    rev.is_hidden = True
                    rev.moderation_reason = payload.admin_notes.strip()
                    rev.moderated_by_user_id = ctx.user.id
                    rev.moderated_at = datetime.now(UTC)
        except ValueError:
            pass

    record_admin_audit(
        db,
        actor_user_id=ctx.user.id,
        action="MODERATION_REPORT_REVIEWED",
        entity_type=report.entity_type,
        entity_id=report.entity_id,
        reason=payload.admin_notes.strip(),
        metadata_json={"status": payload.status, "action_taken": report.action_taken},
    )
    db.commit()
    db.refresh(report)
    return ModerationReportResponse.model_validate(report)


# ---------------------------------------------------------------------------
# Platform Announcements
# ---------------------------------------------------------------------------


@router.get("/announcements", response_model=list[PlatformAnnouncementResponse])
def list_active_announcements(
    ctx: OptionalAuth,
    db: DbSession,
) -> list[PlatformAnnouncementResponse]:
    allowed_audiences: set[str] = {"ALL"}
    if ctx is not None:
        if RoleName.ADMIN.value in ctx.roles:
            allowed_audiences = {"ALL", "CLIENTS", "VENDORS"}
        else:
            if RoleName.CLIENT.value in ctx.roles:
                allowed_audiences.add("CLIENTS")
            if RoleName.VENDOR.value in ctx.roles:
                allowed_audiences.add("VENDORS")
    rows = list(
        db.scalars(
            select(PlatformAnnouncement)
            .where(
                PlatformAnnouncement.is_active.is_(True),
                PlatformAnnouncement.target_audience.in_(allowed_audiences),
            )
            .order_by(PlatformAnnouncement.created_at.desc())
            .limit(20)
        )
    )
    return [PlatformAnnouncementResponse.model_validate(r) for r in rows]


@router.post(
    "/admin/announcements",
    response_model=PlatformAnnouncementResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def create_admin_announcement(
    payload: PlatformAnnouncementCreateRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> PlatformAnnouncementResponse:
    ann = PlatformAnnouncement(
        title=payload.title.strip(),
        body=payload.body.strip(),
        target_audience=payload.target_audience,
        is_active=payload.is_active,
        created_by_user_id=ctx.user.id,
    )
    db.add(ann)
    db.flush()
    record_admin_audit(
        db,
        actor_user_id=ctx.user.id,
        action="ANNOUNCEMENT_CREATED",
        entity_type="ANNOUNCEMENT",
        entity_id=str(ann.id),
        reason=f"Published announcement ({ann.target_audience}).",
    )
    db.commit()
    db.refresh(ann)
    return PlatformAnnouncementResponse.model_validate(ann)


@router.patch(
    "/admin/announcements/{announcement_id}/toggle",
    response_model=PlatformAnnouncementResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def toggle_admin_announcement(
    announcement_id: uuid.UUID,
    ctx: AdminAuth,
    db: DbSession,
) -> PlatformAnnouncementResponse:
    ann = db.get(PlatformAnnouncement, announcement_id)
    if ann is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Announcement not found."
        )
    ann.is_active = not ann.is_active
    record_admin_audit(
        db,
        actor_user_id=ctx.user.id,
        action="ANNOUNCEMENT_TOGGLED",
        entity_type="ANNOUNCEMENT",
        entity_id=str(ann.id),
        reason=f"Set is_active={ann.is_active}.",
    )
    db.commit()
    db.refresh(ann)
    return PlatformAnnouncementResponse.model_validate(ann)


# ---------------------------------------------------------------------------
# Non-Secret Platform Settings
# ---------------------------------------------------------------------------


@router.get("/admin/settings", response_model=list[PlatformSettingResponse])
def list_admin_settings(
    _ctx: AdminAuth,
    db: DbSession,
) -> list[PlatformSettingResponse]:
    rows = list(db.scalars(select(PlatformSetting).order_by(PlatformSetting.key.asc())))
    return [PlatformSettingResponse.model_validate(r) for r in rows]


@router.put(
    "/admin/settings/{key}",
    response_model=PlatformSettingResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def upsert_admin_setting(
    key: str,
    payload: PlatformSettingUpdateRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> PlatformSettingResponse:
    norm_key = key.strip().lower()
    if norm_key not in ALLOWED_SETTING_KEYS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Setting key must be one of: {sorted(ALLOWED_SETTING_KEYS)}.",
        )
    row = db.get(PlatformSetting, norm_key)
    if row is None:
        row = PlatformSetting(key=norm_key, value_json=payload.value_json)
        db.add(row)
    row.value_json = payload.value_json
    row.description = payload.description.strip() if payload.description else row.description
    row.updated_by_user_id = ctx.user.id
    record_admin_audit(
        db,
        actor_user_id=ctx.user.id,
        action="PLATFORM_SETTING_UPDATED",
        entity_type="PLATFORM_SETTING",
        entity_id=norm_key,
        reason=f"Updated non-secret setting '{norm_key}'.",
    )
    db.commit()
    db.refresh(row)
    return PlatformSettingResponse.model_validate(row)


# ---------------------------------------------------------------------------
# Immutable Admin Audit Log Viewer (read-only)
# ---------------------------------------------------------------------------


@router.get("/admin/audit-logs", response_model=list[AdminAuditEventResponse])
def list_admin_audit_logs(
    _ctx: AdminAuth,
    db: DbSession,
    action: str | None = Query(default=None, max_length=80),
    entity_type: str | None = Query(default=None, max_length=48),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[AdminAuditEventResponse]:
    stmt = select(AdminAuditEvent).order_by(AdminAuditEvent.created_at.desc()).limit(limit)
    if action and action.strip():
        stmt = stmt.where(AdminAuditEvent.action == action.strip().upper())
    if entity_type and entity_type.strip():
        stmt = stmt.where(AdminAuditEvent.entity_type == entity_type.strip().upper())
    rows = list(db.scalars(stmt))
    return [AdminAuditEventResponse.model_validate(r) for r in rows]
