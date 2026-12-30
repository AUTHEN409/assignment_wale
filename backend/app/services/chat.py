"""Phase 7 Secure Chat & Order File Management business logic.

Enforces:
- Strict channel-level authorization per order:
  - CLIENT_VENDOR_ADMIN_GROUP: client + assigned vendor + admins
  - ADMIN_CLIENT: client + admins ONLY
  - ADMIN_VENDOR: assigned vendor + admins ONLY
- Immutable message history (controlled admin moderation only).
- Honest malware-scanning state (never fake CLEAN without an actual scanner).
- Private downloads gated by auth, channel permission, and scan status.
- Audit trail for sensitive moderation, admin access, and file events.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.models.auth import User
from app.models.chat import (
    ChatAuditEvent,
    ConversationChannel,
    FileScanStatus,
    OrderConversation,
    OrderConversationReadState,
    OrderFileCategory,
    OrderFileRecord,
    OrderMessage,
)
from app.models.order import Order
from app.models.profile import VendorProfile
from app.schemas.chat import (
    ConversationSummaryResponse,
    OrderFileRecordResponse,
    OrderMessageResponse,
)

# Channels permitted per actor role.
ROLE_ALLOWED_CHANNELS: dict[str, frozenset[str]] = {
    "CLIENT": frozenset(
        {
            ConversationChannel.CLIENT_VENDOR_ADMIN_GROUP.value,
            ConversationChannel.ADMIN_CLIENT.value,
        }
    ),
    "VENDOR": frozenset(
        {
            ConversationChannel.CLIENT_VENDOR_ADMIN_GROUP.value,
            ConversationChannel.ADMIN_VENDOR.value,
        }
    ),
    "ADMIN": frozenset(c.value for c in ConversationChannel),
}

MODERATED_BODY_PLACEHOLDER = "[Message removed by administrator moderation]"


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def sanitize_message_body(raw_body: str, *, max_length: int) -> str:
    """Normalize and reject blank, control-char-only, or oversized message bodies."""
    cleaned = raw_body.replace("\x00", "").strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Message body cannot be empty.",
        )
    if len(cleaned) > max_length:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Message exceeds maximum length of {max_length} characters.",
        )
    return cleaned


def is_download_allowed(file_record: OrderFileRecord, settings: Settings) -> bool:
    """Return True only when a file passes scan policy and is never INFECTED."""
    if file_record.scan_status == FileScanStatus.INFECTED.value:
        return False
    if file_record.scan_status == FileScanStatus.CLEAN.value:
        return True
    if (
        file_record.scan_status == FileScanStatus.PENDING_SCAN.value
        and settings.file_allow_unscanned_downloads
        and not settings.is_production
    ):
        return True
    return False


def ensure_order_conversations(db: Session, order: Order) -> list[OrderConversation]:
    """Ensure all three standard conversations exist for an order (idempotent)."""
    existing = {
        c.channel: c
        for c in db.scalars(
            select(OrderConversation).where(OrderConversation.order_id == order.id)
        ).all()
    }
    created = False
    for ch in ConversationChannel:
        if ch.value not in existing:
            conv = OrderConversation(
                order_id=order.id,
                conversation_reference_id=order.conversation_reference_id,
                channel=ch.value,
                is_locked=False,
            )
            db.add(conv)
            existing[ch.value] = conv
            created = True
    if created:
        db.flush()
    return [existing[ch.value] for ch in ConversationChannel]


def resolve_authorized_order(
    db: Session, *, order_id: uuid.UUID, user_id: uuid.UUID, actor_role: str
) -> Order:
    """Verify the authenticated actor is an authorized participant for the order."""
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    if actor_role == "ADMIN":
        return order
    if actor_role == "CLIENT":
        if order.client_user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
        return order
    if actor_role == "VENDOR":
        vendor = db.scalar(select(VendorProfile).where(VendorProfile.user_id == user_id))
        if vendor is None or order.vendor_profile_id != vendor.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
        return order

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")


def resolve_authorized_conversation(
    db: Session,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    actor_role: str,
) -> tuple[OrderConversation, Order]:
    """Load conversation and verify both order ownership and channel permission."""
    conv = db.get(OrderConversation, conversation_id)
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found."
        )
    allowed_channels = ROLE_ALLOWED_CHANNELS.get(actor_role, frozenset())
    if conv.channel not in allowed_channels:
        # Return 404 to prevent channel/conversation enumeration.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found."
        )
    order = resolve_authorized_order(
        db, order_id=conv.order_id, user_id=user_id, actor_role=actor_role
    )
    return conv, order


def record_chat_audit(
    db: Session,
    *,
    order_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: str,
    action: str,
    conversation_id: uuid.UUID | None = None,
    file_id: uuid.UUID | None = None,
    detail: str | None = None,
) -> None:
    db.add(
        ChatAuditEvent(
            order_id=order_id,
            conversation_id=conversation_id,
            file_id=file_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            detail=detail,
        )
    )


def compute_unread_count(
    db: Session, *, conversation_id: uuid.UUID, user_id: uuid.UUID
) -> int:
    read_state = db.scalar(
        select(OrderConversationReadState).where(
            OrderConversationReadState.conversation_id == conversation_id,
            OrderConversationReadState.user_id == user_id,
        )
    )
    stmt = select(func.count(OrderMessage.id)).where(
        OrderMessage.conversation_id == conversation_id,
        OrderMessage.sender_user_id != user_id,
    )
    if read_state is not None:
        stmt = stmt.where(OrderMessage.created_at > read_state.last_read_at)
    return db.scalar(stmt) or 0


def serialize_file_record(
    record: OrderFileRecord, settings: Settings
) -> OrderFileRecordResponse:
    return OrderFileRecordResponse(
        id=record.id,
        order_id=record.order_id,
        conversation_id=record.conversation_id,
        message_id=record.message_id,
        uploaded_by_user_id=record.uploaded_by_user_id,
        uploader_role=record.uploader_role,
        category=OrderFileCategory(record.category),
        original_filename=record.original_filename,
        version_number=record.version_number,
        mime_type=record.mime_type,
        size_bytes=record.size_bytes,
        sha256_checksum=record.sha256_checksum,
        scan_status=FileScanStatus(record.scan_status),
        scan_engine=record.scan_engine,
        scan_detail=record.scan_detail,
        scanned_at=record.scanned_at,
        download_allowed=is_download_allowed(record, settings),
        created_at=record.created_at,
    )


def serialize_conversation_summary(
    db: Session,
    *,
    conv: OrderConversation,
    order: Order,
    user_id: uuid.UUID,
) -> ConversationSummaryResponse:
    last_msg = db.scalar(
        select(OrderMessage)
        .where(OrderMessage.conversation_id == conv.id)
        .order_by(OrderMessage.created_at.desc())
        .limit(1)
    )
    preview: str | None = None
    if last_msg is not None:
        raw = MODERATED_BODY_PLACEHOLDER if last_msg.is_moderated else last_msg.body
        preview = raw[:120] + ("…" if len(raw) > 120 else "")
    return ConversationSummaryResponse(
        id=conv.id,
        order_id=order.id,
        order_number=order.order_number,
        conversation_reference_id=conv.conversation_reference_id,
        channel=ConversationChannel(conv.channel),
        is_locked=conv.is_locked,
        last_message_at=conv.last_message_at,
        last_message_preview=preview,
        unread_count=compute_unread_count(db, conversation_id=conv.id, user_id=user_id),
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


def serialize_message(
    db: Session,
    msg: OrderMessage,
    settings: Settings,
) -> OrderMessageResponse:
    sender_name = db.scalar(select(User.full_name).where(User.id == msg.sender_user_id))
    body = MODERATED_BODY_PLACEHOLDER if msg.is_moderated else msg.body
    return OrderMessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        order_id=msg.order_id,
        sender_user_id=msg.sender_user_id,
        sender_role=msg.sender_role,
        sender_display_name=sender_name,
        body=body,
        is_moderated=msg.is_moderated,
        moderation_reason=msg.moderation_reason,
        moderated_at=msg.moderated_at,
        attachments=[serialize_file_record(a, settings) for a in msg.attachments],
        created_at=msg.created_at,
    )


def lock_order_for_file_versioning(db: Session, order_id: uuid.UUID) -> None:
    """Serialize file version allocation per order on PostgreSQL (SELECT ... FOR UPDATE).

    Lock scope: parent `orders` row for the duration of the upload transaction, covering
    both `next_file_version(...)` and `OrderFileRecord` insertion. SQLite ignores row locks;
    live PostgreSQL concurrency verification is still required in staging/production.
    """
    stmt = select(Order.id).where(Order.id == order_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    db.execute(stmt).first()


def next_file_version(
    db: Session, *, order_id: uuid.UUID, category: str, original_filename: str
) -> int:
    current_max = db.scalar(
        select(func.max(OrderFileRecord.version_number)).where(
            OrderFileRecord.order_id == order_id,
            OrderFileRecord.category == category,
            OrderFileRecord.original_filename == original_filename,
        )
    )
    return (current_max or 0) + 1


def load_conversation_messages(
    db: Session,
    *,
    conversation_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[OrderMessage], int]:
    total = (
        db.scalar(
            select(func.count(OrderMessage.id)).where(
                OrderMessage.conversation_id == conversation_id
            )
        )
        or 0
    )
    rows = (
        db.scalars(
            select(OrderMessage)
            .where(OrderMessage.conversation_id == conversation_id)
            .options(selectinload(OrderMessage.attachments))
            .order_by(OrderMessage.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return list(rows), total
