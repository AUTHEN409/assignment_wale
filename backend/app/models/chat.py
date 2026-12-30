"""Phase 7 Order-Linked Chat & Secure File Management SQLAlchemy models.

Supports three strict per-order channels:
- CLIENT_VENDOR_ADMIN_GROUP: client, assigned vendor, admins
- ADMIN_CLIENT: client and admins only
- ADMIN_VENDOR: assigned vendor and admins only

Admin internal notes (order_internal_notes) remain strictly separate.
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class ConversationChannel(enum.StrEnum):
    CLIENT_VENDOR_ADMIN_GROUP = "CLIENT_VENDOR_ADMIN_GROUP"
    ADMIN_CLIENT = "ADMIN_CLIENT"
    ADMIN_VENDOR = "ADMIN_VENDOR"


class OrderFileCategory(enum.StrEnum):
    REFERENCE_MATERIAL = "REFERENCE_MATERIAL"
    WORKING_ATTACHMENT = "WORKING_ATTACHMENT"
    FINAL_DELIVERY = "FINAL_DELIVERY"
    REVISION_ATTACHMENT = "REVISION_ATTACHMENT"


class FileScanStatus(enum.StrEnum):
    PENDING_SCAN = "PENDING_SCAN"
    CLEAN = "CLEAN"
    INFECTED = "INFECTED"
    SCAN_FAILED = "SCAN_FAILED"


class OrderConversation(Base):
    """Per-order conversation scoped to one of the three authorized channels."""

    __tablename__ = "order_conversations"
    __table_args__ = (
        UniqueConstraint("order_id", "channel", name="uq_order_conversations_order_channel"),
        Index("ix_order_conversations_order_channel", "order_id", "channel"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    conversation_reference_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), index=True, nullable=False
    )
    channel: Mapped[str] = mapped_column(String(40), nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_message_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    messages: Mapped[list[OrderMessage]] = relationship(
        back_populates="conversation", order_by="OrderMessage.created_at.asc()"
    )
    read_states: Mapped[list[OrderConversationReadState]] = relationship(
        back_populates="conversation"
    )


class OrderMessage(Base):
    """Immutable user-facing message inside an authorized order conversation."""

    __tablename__ = "order_messages"
    __table_args__ = (
        Index("ix_order_messages_conv_created", "conversation_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("order_conversations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    sender_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    sender_role: Mapped[str] = mapped_column(String(24), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)

    # Controlled admin moderation (immutable audit — never silently deleted)
    is_moderated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    moderated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    moderation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    moderated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    conversation: Mapped[OrderConversation] = relationship(back_populates="messages")
    attachments: Mapped[list[OrderFileRecord]] = relationship(back_populates="message")


class OrderConversationReadState(Base):
    """Tracks each participant's last-read timestamp per conversation."""

    __tablename__ = "order_conversation_read_states"
    __table_args__ = (
        UniqueConstraint(
            "conversation_id", "user_id", name="uq_conv_read_state_conv_user"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("order_conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    last_read_message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("order_messages.id", ondelete="SET NULL"), nullable=True
    )
    last_read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    conversation: Mapped[OrderConversation] = relationship(back_populates="read_states")


class OrderFileRecord(Base):
    """Private order/conversation-linked file metadata with checksum & scan status."""

    __tablename__ = "order_file_records"
    __table_args__ = (
        UniqueConstraint(
            "order_id",
            "category",
            "original_filename",
            "version_number",
            name="uq_order_files_order_cat_name_version",
        ),
        CheckConstraint("size_bytes > 0", name="ck_order_files_size_positive"),
        CheckConstraint("version_number >= 1", name="ck_order_files_version_positive"),
        Index("ix_order_files_order_category", "order_id", "category"),
        Index("ix_order_files_scan_status", "scan_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("order_conversations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("order_messages.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    uploader_role: Mapped[str] = mapped_column(String(24), nullable=False)

    category: Mapped[str] = mapped_column(String(32), nullable=False)
    # Versioning: files sharing the same logical name in same order/category increment version
    original_filename: Mapped[str] = mapped_column(String(160), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # UUID-based private storage key (never exposed in API responses)
    storage_backend: Mapped[str] = mapped_column(String(16), default="local", nullable=False)
    storage_key: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)

    # Security / Malware scan state (never mark CLEAN without actual scanner result)
    scan_status: Mapped[str] = mapped_column(
        String(24), default=FileScanStatus.PENDING_SCAN.value, nullable=False
    )
    scan_engine: Mapped[str] = mapped_column(String(64), default="unconfigured", nullable=False)
    scan_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    message: Mapped[OrderMessage | None] = relationship(back_populates="attachments")


class ChatAuditEvent(Base):
    """Audit trail for sensitive chat moderation, admin access, and file events."""

    __tablename__ = "chat_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("order_conversations.id", ondelete="SET NULL"),
        nullable=True,
    )
    file_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("order_file_records.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
