"""Phase 10 Transaction-Safe In-App Notification Service & Optional Email Alerts.

Key guarantees:
- create_notification() adds rows to the caller's DB session WITHOUT committing,
  so notifications never survive a rolled-back business transaction.
- Optional dedupe_key prevents duplicate notifications on retries.
- Never includes passwords, tokens, raw bank/UPI/IFSC details, or private chat text.
- Email dispatch is synchronous and best-effort: failures are logged and NEVER roll back
  completed business transactions.
"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.auth import RoleName, User, UserRole
from app.models.notification import Notification, NotificationType
from app.services.email import EmailService

logger = logging.getLogger("app.notifications")


def create_notification(
    db: Session,
    *,
    user_id: uuid.UUID,
    notification_type: NotificationType | str,
    title: str,
    body: str,
    link_url: str | None = None,
    dedupe_key: str | None = None,
) -> Notification:
    """Create a notification inside the active DB transaction (idempotent on dedupe_key)."""
    if dedupe_key:
        existing = db.scalar(select(Notification).where(Notification.dedupe_key == dedupe_key))
        if existing is not None:
            return existing

    type_val = (
        notification_type.value
        if isinstance(notification_type, NotificationType)
        else str(notification_type)
    )
    notif = Notification(
        user_id=user_id,
        type=type_val,
        title=title.strip()[:160],
        body=body.strip()[:1000],
        link_url=link_url[:255] if link_url else None,
        dedupe_key=dedupe_key[:160] if dedupe_key else None,
        is_read=False,
    )
    db.add(notif)
    db.flush()
    return notif


def get_active_admin_user_ids(db: Session) -> list[uuid.UUID]:
    return list(
        db.scalars(
            select(UserRole.user_id)
            .join(User, User.id == UserRole.user_id)
            .where(UserRole.role == RoleName.ADMIN.value, User.is_active.is_(True))
        )
    )


def notify_admins(
    db: Session,
    *,
    notification_type: NotificationType | str,
    title: str,
    body: str,
    link_url: str | None = None,
    dedupe_prefix: str | None = None,
) -> list[Notification]:
    admin_ids = get_active_admin_user_ids(db)
    created: list[Notification] = []
    for admin_id in admin_ids:
        key = f"{dedupe_prefix}:{admin_id}" if dedupe_prefix else None
        created.append(
            create_notification(
                db,
                user_id=admin_id,
                notification_type=notification_type,
                title=title,
                body=body,
                link_url=link_url,
                dedupe_key=key,
            )
        )
    return created


def send_notification_email_safe(
    db: Session,
    *,
    user_id: uuid.UUID,
    subject: str,
    body: str,
    link_url: str | None = None,
    settings: Settings | None = None,
) -> bool:
    """Best-effort synchronous email alert. Never raises or rolls back transactions."""
    try:
        user_email = db.scalar(
            select(User.email).where(User.id == user_id, User.is_active.is_(True))
        )
        if not user_email:
            return False
        resolved = settings or get_settings()
        # In production without SMTP configured, skip cleanly rather than crashing.
        if resolved.email_provider == "console" and resolved.is_production:
            logger.warning("notification_email_skipped_console_prod", extra={"event": "email_skip"})
            return False
        EmailService(resolved).send_notification_email(
            to_email=user_email,
            subject=subject,
            body=body,
            link_url=link_url,
        )
        return True
    except Exception:  # noqa: BLE001
        logger.exception("notification_email_failed", extra={"event": "notification_email_failed"})
        return False
