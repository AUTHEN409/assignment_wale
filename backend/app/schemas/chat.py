"""Pydantic v2 schemas for Phase 7 Secure Chat & File Management.

Security guarantees:
- storage_key and filesystem paths are NEVER exposed in any response schema.
- Sender identity/role are always derived server-side from the authenticated session.
- Admin internal notes are never mixed into chat schemas.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.chat import ConversationChannel, FileScanStatus, OrderFileCategory


class OrderFileRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    conversation_id: uuid.UUID
    message_id: uuid.UUID | None
    uploaded_by_user_id: uuid.UUID
    uploader_role: str
    category: OrderFileCategory
    original_filename: str
    version_number: int
    mime_type: str
    size_bytes: int
    sha256_checksum: str
    scan_status: FileScanStatus
    scan_engine: str
    scan_detail: str | None
    scanned_at: datetime | None
    download_allowed: bool = False
    created_at: datetime


class OrderMessageResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    order_id: uuid.UUID
    sender_user_id: uuid.UUID
    sender_role: str
    sender_display_name: str | None = None
    body: str
    is_moderated: bool
    moderation_reason: str | None = None
    moderated_at: datetime | None = None
    attachments: list[OrderFileRecordResponse] = Field(default_factory=list)
    created_at: datetime


class OrderMessageCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=20000)


class OrderMessageModerateRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class ConversationSummaryResponse(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    order_number: str
    conversation_reference_id: uuid.UUID
    channel: ConversationChannel
    is_locked: bool
    last_message_at: datetime | None
    last_message_preview: str | None = None
    unread_count: int = 0
    created_at: datetime
    updated_at: datetime


class ConversationMessagesResponse(BaseModel):
    conversation: ConversationSummaryResponse
    items: list[OrderMessageResponse]
    total: int
    page: int
    page_size: int


class ConversationReadUpdateRequest(BaseModel):
    last_read_message_id: uuid.UUID | None = None


class ChatAuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    conversation_id: uuid.UUID | None
    file_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    actor_role: str
    action: str
    detail: str | None
    created_at: datetime


class ConversationFilesResponse(BaseModel):
    items: list[OrderFileRecordResponse]
    total: int


class AdminConversationLockRequest(BaseModel):
    is_locked: bool
    reason: str = Field(min_length=5, max_length=1000)
