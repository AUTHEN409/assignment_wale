"""Phase 7 Order-Linked Secure Chat & Private File Management endpoints.

Supports all three channels with strict RBAC, ownership, CSRF, and rate limiting:
- CLIENT_VENDOR_ADMIN_GROUP: client + assigned vendor + admins
- ADMIN_CLIENT: client + admins ONLY
- ADMIN_VENDOR: assigned vendor + admins ONLY

Real-time transport: Authenticated REST polling (documented limitation: no Redis
pub/sub broker is provisioned for multi-task WebSockets).
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_current_auth_context, require_roles, verify_csrf_token
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.chat import (
    ChatAuditEvent,
    ConversationChannel,
    OrderConversationReadState,
    OrderFileCategory,
    OrderFileRecord,
    OrderMessage,
)
from app.models.notification import NotificationType
from app.models.profile import VendorProfile
from app.schemas.chat import (
    AdminConversationLockRequest,
    ChatAuditEventResponse,
    ConversationFilesResponse,
    ConversationMessagesResponse,
    ConversationReadUpdateRequest,
    ConversationSummaryResponse,
    OrderFileRecordResponse,
    OrderMessageCreateRequest,
    OrderMessageModerateRequest,
    OrderMessageResponse,
)
from app.services.chat import (
    ROLE_ALLOWED_CHANNELS,
    ensure_order_conversations,
    is_download_allowed,
    load_conversation_messages,
    lock_order_for_file_versioning,
    next_file_version,
    record_chat_audit,
    resolve_authorized_conversation,
    resolve_authorized_order,
    sanitize_message_body,
    serialize_conversation_summary,
    serialize_file_record,
    serialize_message,
)
from app.services.malware_scanner import get_malware_scanner, scan_upload_or_reject
from app.services.notifications import create_notification, notify_admins
from app.services.storage import (
    build_order_storage_key,
    get_storage_backend,
    read_validated_order_attachment,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat-and-files"])

AnyAuth = Annotated[AuthContext, Depends(get_current_auth_context)]
AdminAuth = Annotated[AuthContext, Depends(require_roles("ADMIN"))]


def _primary_role_for_order(ctx: AuthContext) -> str:
    """Resolve effective role in deterministic priority order: ADMIN > VENDOR > CLIENT."""
    if "ADMIN" in ctx.roles:
        return "ADMIN"
    if "VENDOR" in ctx.roles:
        return "VENDOR"
    if "CLIENT" in ctx.roles:
        return "CLIENT"
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Role not authorized.")


@router.get(
    "/orders/{order_id}/conversations",
    response_model=list[ConversationSummaryResponse],
    summary="List authorized conversations for an order",
)
def list_order_conversations(
    order_id: uuid.UUID,
    ctx: AnyAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[ConversationSummaryResponse]:
    actor_role = _primary_role_for_order(ctx)
    order = resolve_authorized_order(
        db, order_id=order_id, user_id=ctx.user.id, actor_role=actor_role
    )
    conversations = ensure_order_conversations(db, order)
    db.commit()

    allowed = ROLE_ALLOWED_CHANNELS[actor_role]
    return [
        serialize_conversation_summary(db, conv=c, order=order, user_id=ctx.user.id)
        for c in conversations
        if c.channel in allowed
    ]


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=ConversationMessagesResponse,
    summary="Get paginated message history for an authorized conversation",
)
def get_conversation_messages(
    conversation_id: uuid.UUID,
    ctx: AnyAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> ConversationMessagesResponse:
    actor_role = _primary_role_for_order(ctx)
    conv, order = resolve_authorized_conversation(
        db, conversation_id=conversation_id, user_id=ctx.user.id, actor_role=actor_role
    )
    messages, total = load_conversation_messages(
        db, conversation_id=conv.id, page=page, page_size=page_size
    )
    return ConversationMessagesResponse(
        conversation=serialize_conversation_summary(
            db, conv=conv, order=order, user_id=ctx.user.id
        ),
        items=[serialize_message(db, m, settings) for m in messages],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=OrderMessageResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Send a message in an authorized order conversation",
)
def send_conversation_message(
    conversation_id: uuid.UUID,
    payload: OrderMessageCreateRequest,
    ctx: AnyAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> OrderMessageResponse:
    rate_limiter.check(
        f"chat_send:{ctx.user.id}",
        limit=settings.rate_limit_chat_send_max,
        window_seconds=settings.rate_limit_chat_send_window_seconds,
    )
    actor_role = _primary_role_for_order(ctx)
    conv, order = resolve_authorized_conversation(
        db, conversation_id=conversation_id, user_id=ctx.user.id, actor_role=actor_role
    )
    if conv.is_locked and actor_role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This conversation is currently locked by an administrator.",
        )

    cleaned_body = sanitize_message_body(payload.body, max_length=settings.chat_max_message_length)
    now = datetime.now(UTC)
    msg = OrderMessage(
        conversation_id=conv.id,
        order_id=order.id,
        sender_user_id=ctx.user.id,
        sender_role=actor_role,
        body=cleaned_body,
        created_at=now,
    )
    db.add(msg)
    conv.last_message_at = now
    conv.updated_at = now
    db.flush()

    if actor_role == "ADMIN" and conv.channel in {
        ConversationChannel.ADMIN_CLIENT.value,
        ConversationChannel.ADMIN_VENDOR.value,
    }:
        record_chat_audit(
            db,
            order_id=order.id,
            conversation_id=conv.id,
            actor_user_id=ctx.user.id,
            actor_role=actor_role,
            action="ADMIN_MESSAGE_SENT",
            detail=f"Channel={conv.channel}",
        )

    # Phase 10: Notify authorized participants EXCEPT sender; NEVER include message body.
    vendor_uid = db.scalar(
        select(VendorProfile.user_id).where(VendorProfile.id == order.vendor_profile_id)
    )
    if conv.channel == ConversationChannel.CLIENT_VENDOR_ADMIN_GROUP.value:
        if order.client_user_id != ctx.user.id:
            create_notification(
                db,
                user_id=order.client_user_id,
                notification_type=NotificationType.CHAT_MESSAGE,
                title=f"New message on {order.order_number}",
                body="You have a new message in your order conversation.",
                link_url=f"/client/orders/{order.id}",
                dedupe_key=f"chat:{msg.id}:{order.client_user_id}",
            )
        if vendor_uid is not None and vendor_uid != ctx.user.id:
            create_notification(
                db,
                user_id=vendor_uid,
                notification_type=NotificationType.CHAT_MESSAGE,
                title=f"New message on {order.order_number}",
                body="You have a new message in your order conversation.",
                link_url=f"/vendor/orders/{order.id}",
                dedupe_key=f"chat:{msg.id}:{vendor_uid}",
            )
        if actor_role != "ADMIN":
            notify_admins(
                db,
                notification_type=NotificationType.CHAT_MESSAGE,
                title=f"New message on {order.order_number}",
                body="A new message was posted in the order group chat.",
                link_url=f"/admin/orders/{order.id}",
                dedupe_prefix=f"chat:{msg.id}:admin",
            )
    elif conv.channel == ConversationChannel.ADMIN_CLIENT.value:
        if actor_role == "ADMIN":
            create_notification(
                db,
                user_id=order.client_user_id,
                notification_type=NotificationType.CHAT_MESSAGE,
                title=f"Admin message on {order.order_number}",
                body="An administrator sent you a message.",
                link_url=f"/client/orders/{order.id}",
                dedupe_key=f"chat:{msg.id}:{order.client_user_id}",
            )
        else:
            notify_admins(
                db,
                notification_type=NotificationType.CHAT_MESSAGE,
                title=f"Client message on {order.order_number}",
                body="A client sent a message in the private admin chat.",
                link_url=f"/admin/orders/{order.id}",
                dedupe_prefix=f"chat:{msg.id}:admin",
            )
    elif conv.channel == ConversationChannel.ADMIN_VENDOR.value:
        if actor_role == "ADMIN" and vendor_uid is not None:
            create_notification(
                db,
                user_id=vendor_uid,
                notification_type=NotificationType.CHAT_MESSAGE,
                title=f"Admin message on {order.order_number}",
                body="An administrator sent you a message.",
                link_url=f"/vendor/orders/{order.id}",
                dedupe_key=f"chat:{msg.id}:{vendor_uid}",
            )
        elif actor_role != "ADMIN":
            notify_admins(
                db,
                notification_type=NotificationType.CHAT_MESSAGE,
                title=f"Writer message on {order.order_number}",
                body="A writer sent a message in the private admin chat.",
                link_url=f"/admin/orders/{order.id}",
                dedupe_prefix=f"chat:{msg.id}:admin",
            )

    db.commit()
    loaded = db.scalar(
        select(OrderMessage)
        .where(OrderMessage.id == msg.id)
        .options(selectinload(OrderMessage.attachments))
    )
    assert loaded is not None
    return serialize_message(db, loaded, settings)


@router.post(
    "/conversations/{conversation_id}/read",
    response_model=ConversationSummaryResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Mark messages as read for the authenticated participant",
)
def mark_conversation_read(
    conversation_id: uuid.UUID,
    payload: ConversationReadUpdateRequest,
    ctx: AnyAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ConversationSummaryResponse:
    actor_role = _primary_role_for_order(ctx)
    conv, order = resolve_authorized_conversation(
        db, conversation_id=conversation_id, user_id=ctx.user.id, actor_role=actor_role
    )
    if payload.last_read_message_id is not None:
        ref_msg = db.get(OrderMessage, payload.last_read_message_id)
        if ref_msg is None or ref_msg.conversation_id != conv.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Referenced message does not belong to this conversation.",
            )
    now = datetime.now(UTC)
    state = db.scalar(
        select(OrderConversationReadState).where(
            OrderConversationReadState.conversation_id == conv.id,
            OrderConversationReadState.user_id == ctx.user.id,
        )
    )
    if state is None:
        state = OrderConversationReadState(
            conversation_id=conv.id,
            user_id=ctx.user.id,
            last_read_message_id=payload.last_read_message_id,
            last_read_at=now,
        )
        db.add(state)
    else:
        state.last_read_message_id = payload.last_read_message_id
        state.last_read_at = now
    db.commit()
    return serialize_conversation_summary(db, conv=conv, order=order, user_id=ctx.user.id)


@router.post(
    "/conversations/{conversation_id}/files",
    response_model=OrderFileRecordResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Upload a private attachment to an authorized conversation",
)
async def upload_conversation_file(
    conversation_id: uuid.UUID,
    ctx: AnyAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File(...)],
    category: Annotated[OrderFileCategory, Form()] = OrderFileCategory.WORKING_ATTACHMENT,
    message_id: Annotated[uuid.UUID | None, Form()] = None,
) -> OrderFileRecordResponse:
    rate_limiter.check(
        f"order_upload:{ctx.user.id}",
        limit=settings.rate_limit_order_upload_max,
        window_seconds=settings.rate_limit_order_upload_window_seconds,
    )
    actor_role = _primary_role_for_order(ctx)
    conv, order = resolve_authorized_conversation(
        db, conversation_id=conversation_id, user_id=ctx.user.id, actor_role=actor_role
    )
    if conv.is_locked and actor_role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot upload files to a locked conversation.",
        )

    if message_id is not None:
        linked_msg = db.get(OrderMessage, message_id)
        if linked_msg is None or linked_msg.conversation_id != conv.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Linked message does not belong to this conversation.",
            )

    data, safe_name, ext, normalized_mime, checksum = await read_validated_order_attachment(
        upload=file, settings=settings
    )

    scanner = get_malware_scanner(settings)
    try:
        scan_result = scan_upload_or_reject(
            data,
            settings=settings,
            category=category.value,
            scanner=scanner,
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT:
            record_chat_audit(
                db,
                order_id=order.id,
                conversation_id=conv.id,
                actor_user_id=ctx.user.id,
                actor_role=actor_role,
                action="FILE_UPLOAD_BLOCKED_INFECTED",
                detail="Blocked infected upload before storage save.",
            )
            db.commit()
        raise

    storage = get_storage_backend(settings)
    storage_key = build_order_storage_key(order_id=order.id, extension=ext)
    storage.save(storage_key, data)

    try:
        # Lock parent order row (PostgreSQL FOR UPDATE) to serialize version allocation
        # and cover both MAX(version_number)+1 and OrderFileRecord insertion.
        lock_order_for_file_versioning(db, order.id)
        version_num = next_file_version(
            db, order_id=order.id, category=category.value, original_filename=safe_name
        )
        record = OrderFileRecord(
            order_id=order.id,
            conversation_id=conv.id,
            message_id=message_id,
            uploaded_by_user_id=ctx.user.id,
            uploader_role=actor_role,
            category=category.value,
            original_filename=safe_name,
            version_number=version_num,
            storage_backend=storage.backend_name,
            storage_key=storage_key,
            mime_type=normalized_mime,
            size_bytes=len(data),
            sha256_checksum=checksum,
            scan_status=scan_result.status.value,
            scan_engine=scan_result.engine,
            scan_detail=scan_result.detail,
            scanned_at=scan_result.scanned_at,
        )
        db.add(record)
        db.flush()

        record_chat_audit(
            db,
            order_id=order.id,
            conversation_id=conv.id,
            file_id=record.id,
            actor_user_id=ctx.user.id,
            actor_role=actor_role,
            action="FILE_UPLOADED",
            detail=f"category={category.value} scan={scan_result.status.value} v={version_num}",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        try:
            storage.delete(storage_key)
        except Exception as cleanup_exc:  # noqa: BLE001
            logger.warning(
                "Failed to delete orphaned upload %s after IntegrityError: %s",
                storage_key,
                cleanup_exc,
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="File version conflict during concurrent upload. Please retry.",
        ) from exc
    except Exception:
        db.rollback()
        try:
            storage.delete(storage_key)
        except Exception as cleanup_exc:  # noqa: BLE001
            logger.warning(
                "Failed to delete orphaned upload %s after DB error: %s",
                storage_key,
                cleanup_exc,
            )
        raise
    return serialize_file_record(record, settings)


@router.get(
    "/conversations/{conversation_id}/files",
    response_model=ConversationFilesResponse,
    summary="List private files shared in an authorized conversation",
)
def list_conversation_files(
    conversation_id: uuid.UUID,
    ctx: AnyAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ConversationFilesResponse:
    actor_role = _primary_role_for_order(ctx)
    conv, _ = resolve_authorized_conversation(
        db, conversation_id=conversation_id, user_id=ctx.user.id, actor_role=actor_role
    )
    rows = db.scalars(
        select(OrderFileRecord)
        .where(OrderFileRecord.conversation_id == conv.id)
        .order_by(OrderFileRecord.created_at.desc())
    ).all()
    items = [serialize_file_record(r, settings) for r in rows]
    return ConversationFilesResponse(items=items, total=len(items))


@router.get(
    "/order-files/{file_id}/download",
    summary="Authenticated private download gated by channel permission & scan policy",
)
def download_order_file(
    file_id: uuid.UUID,
    ctx: AnyAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    actor_role = _primary_role_for_order(ctx)
    record = db.get(OrderFileRecord, file_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")

    # Verifies both order ownership and channel permission (prevents guessing IDs)
    resolve_authorized_conversation(
        db, conversation_id=record.conversation_id, user_id=ctx.user.id, actor_role=actor_role
    )

    if not is_download_allowed(record, settings):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "File download blocked until security/malware scanning passes "
                f"(current status: {record.scan_status})."
            ),
        )

    storage = get_storage_backend(settings)
    raw_bytes = storage.read(record.storage_key)

    record_chat_audit(
        db,
        order_id=record.order_id,
        conversation_id=record.conversation_id,
        file_id=record.id,
        actor_user_id=ctx.user.id,
        actor_role=actor_role,
        action="FILE_DOWNLOADED",
        detail=f"v={record.version_number}",
    )
    db.commit()

    safe_download_name = record.original_filename.replace('"', "_")
    return Response(
        content=raw_bytes,
        media_type=record.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_download_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


# ---------------------------------------------------------------------------
# ADMIN MODERATION & AUDIT ENDPOINTS
# ---------------------------------------------------------------------------


@router.post(
    "/admin/messages/{message_id}/moderate",
    response_model=OrderMessageResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Admin-controlled message moderation (preserves immutable audit history)",
)
def admin_moderate_message(
    message_id: uuid.UUID,
    payload: OrderMessageModerateRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> OrderMessageResponse:
    msg = db.scalar(
        select(OrderMessage)
        .where(OrderMessage.id == message_id)
        .options(selectinload(OrderMessage.attachments))
    )
    if msg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found.")

    msg.is_moderated = True
    msg.moderated_by_user_id = ctx.user.id
    msg.moderation_reason = payload.reason
    msg.moderated_at = datetime.now(UTC)

    record_chat_audit(
        db,
        order_id=msg.order_id,
        conversation_id=msg.conversation_id,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        action="MESSAGE_MODERATED",
        detail=f"message_id={msg.id} reason={payload.reason[:180]}",
    )
    db.commit()
    return serialize_message(db, msg, settings)


@router.post(
    "/admin/conversations/{conversation_id}/lock",
    response_model=ConversationSummaryResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Admin lock/unlock an order conversation",
)
def admin_lock_conversation(
    conversation_id: uuid.UUID,
    payload: AdminConversationLockRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ConversationSummaryResponse:
    conv, order = resolve_authorized_conversation(
        db, conversation_id=conversation_id, user_id=ctx.user.id, actor_role="ADMIN"
    )
    conv.is_locked = payload.is_locked
    conv.updated_at = datetime.now(UTC)
    record_chat_audit(
        db,
        order_id=order.id,
        conversation_id=conv.id,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        action="CONVERSATION_LOCKED" if payload.is_locked else "CONVERSATION_UNLOCKED",
        detail=payload.reason[:240],
    )
    db.commit()
    return serialize_conversation_summary(db, conv=conv, order=order, user_id=ctx.user.id)


@router.get(
    "/admin/orders/{order_id}/chat-audit",
    response_model=list[ChatAuditEventResponse],
    summary="View chat & file audit trail for an order (ADMIN only)",
)
def list_order_chat_audit(
    order_id: uuid.UUID,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[ChatAuditEventResponse]:
    _ = ctx
    rows = db.scalars(
        select(ChatAuditEvent)
        .where(ChatAuditEvent.order_id == order_id)
        .order_by(ChatAuditEvent.created_at.desc())
        .limit(100)
    ).all()
    return [ChatAuditEventResponse.model_validate(r) for r in rows]
