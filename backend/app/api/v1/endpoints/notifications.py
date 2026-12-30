"""Phase 10 In-App Notification API endpoints.

Strict rules:
- Authenticated users only.
- Strictly scoped to authenticated user's own notifications (404 on cross-user access).
- CSRF required on all state-changing mutations.
- Mark-read operations are idempotent.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth_context, verify_csrf_token
from app.db.session import get_db
from app.models.notification import Notification
from app.schemas.notification import (
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationResponse,
    UnreadCountResponse,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])

AnyAuth = Annotated[AuthContext, Depends(get_current_auth_context)]
DbSession = Annotated[Session, Depends(get_db)]


def _unread_count(db: Session, user_id: uuid.UUID) -> int:
    return int(
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )


@router.get("", response_model=NotificationListResponse)
def list_notifications(
    ctx: AnyAuth,
    db: DbSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    unread_only: bool = Query(default=False),
) -> NotificationListResponse:
    base = select(Notification).where(Notification.user_id == ctx.user.id)
    count_stmt = select(func.count(Notification.id)).where(Notification.user_id == ctx.user.id)
    if unread_only:
        base = base.where(Notification.is_read.is_(False))
        count_stmt = count_stmt.where(Notification.is_read.is_(False))

    total = int(db.scalar(count_stmt) or 0)
    rows = list(
        db.scalars(
            base.order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(r) for r in rows],
        unread_count=_unread_count(db, ctx.user.id),
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
def get_unread_count(
    ctx: AnyAuth,
    db: DbSession,
) -> UnreadCountResponse:
    return UnreadCountResponse(unread_count=_unread_count(db, ctx.user.id))


@router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def mark_notification_read(
    notification_id: uuid.UUID,
    ctx: AnyAuth,
    db: DbSession,
) -> NotificationResponse:
    notif = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == ctx.user.id,
        )
    )
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(UTC)
        db.commit()
        db.refresh(notif)
    return NotificationResponse.model_validate(notif)


@router.post(
    "/read-all",
    response_model=MarkAllReadResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def mark_all_notifications_read(
    ctx: AnyAuth,
    db: DbSession,
) -> MarkAllReadResponse:
    now = datetime.now(UTC)
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == ctx.user.id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=now)
    )
    db.commit()
    return MarkAllReadResponse(
        marked_count=int(result.rowcount or 0),
        unread_count=0,
    )
