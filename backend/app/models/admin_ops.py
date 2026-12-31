"""Phase 12 Admin Control Center models.

- AdminAuditEvent: Immutable log of administrative actions (ORM append-only; no edit/delete API).
- ModerationReport: User reports, portfolio/media moderation items & complaints.
- PlatformAnnouncement: Targeted announcements published by admins.
- PlatformSetting: Non-secret validated operational settings (never stores credentials/secrets).
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Text, Uuid, event
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class ModerationEntityType(enum.StrEnum):
    USER = "USER"
    VENDOR_PROFILE = "VENDOR_PROFILE"
    PORTFOLIO_ITEM = "PORTFOLIO_ITEM"
    MEDIA_FILE = "MEDIA_FILE"
    ORDER = "ORDER"
    ORDER_REVIEW = "ORDER_REVIEW"
    OTHER = "OTHER"


class ModerationStatus(enum.StrEnum):
    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class AdminAuditEvent(Base):
    """Append-only administrative action audit trail."""

    __tablename__ = "admin_audit_events"
    __table_args__ = (
        Index("ix_admin_audit_entity", "entity_type", "entity_id"),
        Index("ix_admin_audit_actor_created", "actor_user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    outcome: Mapped[str] = mapped_column(String(16), default="SUCCESS", nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )


@event.listens_for(AdminAuditEvent, "before_update")
def _prevent_admin_audit_update(_mapper: Any, _connection: Any, _target: AdminAuditEvent) -> None:
    """Enforce ORM-level append-only behavior on AdminAuditEvent (PG + SQLite)."""
    raise ValueError("AdminAuditEvent records are append-only and cannot be modified.")


@event.listens_for(AdminAuditEvent, "before_delete")
def _prevent_admin_audit_delete(_mapper: Any, _connection: Any, _target: AdminAuditEvent) -> None:
    """Enforce ORM-level append-only behavior on AdminAuditEvent (PG + SQLite)."""
    raise ValueError("AdminAuditEvent records are append-only and cannot be deleted.")


class ModerationReport(Base):
    """Reported content, complaints & non-destructive moderation workflow."""

    __tablename__ = "moderation_reports"
    __table_args__ = (
        Index("ix_moderation_reports_status_created", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reporter_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    entity_type: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default=ModerationStatus.OPEN.value, index=True, nullable=False
    )
    action_taken: Mapped[str | None] = mapped_column(String(64), nullable=True)
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class PlatformAnnouncement(Base):
    """Platform-wide or role-targeted operational announcements."""

    __tablename__ = "platform_announcements"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    target_audience: Mapped[str] = mapped_column(String(24), default="ALL", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class PlatformSetting(Base):
    """Non-secret validated operational settings managed from Admin Control Center."""

    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True, nullable=False)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
