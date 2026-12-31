"""Phase 14 Pydantic schemas for verified order reviews and ratings."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class OrderReviewCreateRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class OrderReviewUpdateRequest(BaseModel):
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class VendorReviewReplyRequest(BaseModel):
    reply: str = Field(min_length=2, max_length=2000)


class AdminReviewModerateRequest(BaseModel):
    is_hidden: bool
    reason: str = Field(min_length=5, max_length=500)


class PublicOrderReviewItem(BaseModel):
    """Public review schema — strictly omits client email, phone, address, and user_id."""

    id: uuid.UUID
    reviewer_label: str
    rating: int
    comment: str | None = None
    vendor_reply: str | None = None
    vendor_replied_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PublicWriterReviewsPage(BaseModel):
    vendor_id: uuid.UUID
    average_rating: float | None = None
    review_count: int = 0
    items: list[PublicOrderReviewItem] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 10


class OrderReviewDetailResponse(BaseModel):
    """Order-scoped review detail for authorized order participants and ADMIN."""

    id: uuid.UUID
    order_id: uuid.UUID
    vendor_profile_id: uuid.UUID
    rating: int
    comment: str | None = None
    vendor_reply: str | None = None
    vendor_replied_at: datetime | None = None
    is_hidden: bool = False
    moderation_reason: str | None = None
    can_edit: bool = False
    edit_window_ends_at: datetime
    created_at: datetime
    updated_at: datetime
