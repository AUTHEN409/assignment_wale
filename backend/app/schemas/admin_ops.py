"""Pydantic v2 schemas for Phase 12 Admin Control Center & Platform Operations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AdminAuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    action: str
    entity_type: str
    entity_id: str | None
    outcome: str
    reason: str | None
    metadata_json: dict[str, Any] | None
    created_at: datetime


class AdminOverviewResponse(BaseModel):
    total_users: int
    active_users: int
    suspended_users: int
    total_clients: int
    total_vendors: int
    pending_vendor_verifications: int
    total_orders: int
    pending_orders: int
    active_orders: int
    completed_orders: int
    cancelled_orders: int
    disputed_orders: int
    pending_payments: int
    pending_refunds: int
    open_moderation_reports: int
    recent_admin_activity: list[AdminAuditEventResponse] = Field(default_factory=list)


class AdminUserListItem(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    roles: list[str]
    is_active: bool
    is_email_verified: bool
    created_at: datetime


class AdminUserListResponse(BaseModel):
    items: list[AdminUserListItem]
    total: int
    page: int
    page_size: int


class AdminUserStatusUpdateRequest(BaseModel):
    is_active: bool
    reason: str = Field(..., min_length=5, max_length=500)


class AdminClientDirectoryItem(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    city: str | None = None
    state: str | None = None
    completion_percentage: int = 0
    order_count: int = 0
    created_at: datetime


class ModerationReportCreateRequest(BaseModel):
    entity_type: Literal[
        "USER",
        "VENDOR_PROFILE",
        "PORTFOLIO_ITEM",
        "MEDIA_FILE",
        "ORDER",
        "ORDER_REVIEW",
        "OTHER",
    ]
    entity_id: str = Field(..., min_length=1, max_length=64)
    reason: str = Field(..., min_length=5, max_length=240)
    description: str | None = Field(default=None, max_length=2000)


class ModerationReportReviewRequest(BaseModel):
    status: Literal["UNDER_REVIEW", "RESOLVED", "DISMISSED"]
    action_taken: Literal["NO_ACTION", "HIDE_CONTENT", "WARN_USER", "SUSPEND_USER"] | None = None
    admin_notes: str = Field(..., min_length=3, max_length=1500)


class ModerationReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reporter_user_id: uuid.UUID | None
    entity_type: str
    entity_id: str
    reason: str
    description: str | None
    status: str
    action_taken: str | None
    admin_notes: str | None
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    created_at: datetime


class PlatformAnnouncementCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    body: str = Field(..., min_length=5, max_length=2000)
    target_audience: Literal["ALL", "CLIENTS", "VENDORS"] = "ALL"
    is_active: bool = True


class PlatformAnnouncementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    body: str
    target_audience: str
    is_active: bool
    created_by_user_id: uuid.UUID | None
    created_at: datetime


_FORBIDDEN_SETTING_SUBSTRINGS = (
    "password",
    "secret",
    "token",
    "api_key",
    "credential",
    "private_key",
)


class PlatformSettingUpdateRequest(BaseModel):
    value_json: dict[str, Any]
    description: str | None = Field(default=None, max_length=255)

    @field_validator("value_json")
    @classmethod
    def reject_secret_like_keys(cls, value: dict[str, Any]) -> dict[str, Any]:
        for k in value:
            low = str(k).lower()
            if any(bad in low for bad in _FORBIDDEN_SETTING_SUBSTRINGS):
                raise ValueError(f"Secret-like key '{k}' is not permitted in platform settings.")
        return value


class PlatformSettingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    value_json: dict[str, Any]
    description: str | None
    updated_by_user_id: uuid.UUID | None
    updated_at: datetime
