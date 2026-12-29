"""Role-protected portal verification and admin role-management endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    get_client_ip,
    get_user_agent,
    require_roles,
    verify_csrf_token,
)
from app.db.session import get_db
from app.models.auth import RoleName, User, UserRole
from app.schemas.auth import AdminUpdateRoleRequest, RolePortalResponse, UserSummary
from app.services.auth import build_user_summary, record_audit_event

router = APIRouter(tags=["Role Portals & RBAC"])


@router.get("/client/me", response_model=RolePortalResponse, summary="Client portal access check")
def client_portal_me(
    ctx: Annotated[AuthContext, Depends(require_roles(RoleName.CLIENT.value))],
    db: Annotated[Session, Depends(get_db)],
) -> RolePortalResponse:
    return RolePortalResponse(
        portal="CLIENT",
        message="Client authorization verified.",
        user=build_user_summary(db, ctx.user),
    )


@router.get("/vendor/me", response_model=RolePortalResponse, summary="Vendor portal access check")
def vendor_portal_me(
    ctx: Annotated[AuthContext, Depends(require_roles(RoleName.VENDOR.value))],
    db: Annotated[Session, Depends(get_db)],
) -> RolePortalResponse:
    return RolePortalResponse(
        portal="VENDOR",
        message="Vendor authorization verified.",
        user=build_user_summary(db, ctx.user),
    )


@router.get("/admin/me", response_model=RolePortalResponse, summary="Admin portal access check")
def admin_portal_me(
    ctx: Annotated[AuthContext, Depends(require_roles(RoleName.ADMIN.value))],
    db: Annotated[Session, Depends(get_db)],
) -> RolePortalResponse:
    return RolePortalResponse(
        portal="ADMIN",
        message="Admin authorization verified.",
        user=build_user_summary(db, ctx.user),
    )


@router.patch(
    "/admin/users/{user_id}/role",
    response_model=UserSummary,
    dependencies=[Depends(verify_csrf_token)],
    summary="Assign or update a user's role (ADMIN only)",
)
def admin_update_user_role(
    user_id: uuid.UUID,
    payload: AdminUpdateRoleRequest,
    request: Request,
    ctx: Annotated[AuthContext, Depends(require_roles(RoleName.ADMIN.value))],
    db: Annotated[Session, Depends(get_db)],
) -> UserSummary:
    target_user = db.get(User, user_id)
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    existing = db.scalars(select(UserRole).where(UserRole.user_id == user_id)).all()
    if user_id == ctx.user.id and payload.role != RoleName.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot remove their own ADMIN role.",
        )

    for role_row in existing:
        if role_row.role != payload.role:
            db.delete(role_row)

    matching = db.scalar(
        select(UserRole).where(UserRole.user_id == user_id, UserRole.role == payload.role)
    )
    if matching is None:
        db.add(
            UserRole(
                user_id=user_id,
                role=payload.role,
                admin_subrole=payload.admin_subrole
                if payload.role == RoleName.ADMIN.value
                else None,
                assigned_by_user_id=ctx.user.id,
            )
        )
    elif payload.role == RoleName.ADMIN.value:
        matching.admin_subrole = payload.admin_subrole
        matching.assigned_by_user_id = ctx.user.id

    target_user.onboarding_completed = True
    record_audit_event(
        db,
        event_type="admin_role_updated",
        outcome="success",
        user_id=target_user.id,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        metadata={"assigned_role": payload.role, "actor_id": str(ctx.user.id)},
    )
    db.commit()
    return build_user_summary(db, target_user)
