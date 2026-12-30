"""Pydantic v2 schemas for Phase 6 Order Management System.

Enforces strict role-based response separation:
- ClientOrderResponse omits admin internal notes and dispute admin_notes.
- VendorOrderResponse omits admin internal notes, dispute admin_notes, and
  redacts client pickup address/contact unless physical handling is active.
- AdminOrderResponse exposes full operational details including internal notes.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.order import (
    DisputeStatus,
    LogisticsStatus,
    OrderStatus,
    ReviewDecisionStatus,
)


class OrderStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_role: str
    previous_status: str
    new_status: str
    reason: str | None
    created_at: datetime


class OrderMilestoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None
    sort_order: int
    is_completed: bool
    completed_at: datetime | None
    created_at: datetime


class OrderMilestoneCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    sort_order: int = Field(default=0, ge=0, le=100)


class OrderMilestoneUpdateRequest(BaseModel):
    is_completed: bool


class OrderDeadlineChangeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    requested_by_user_id: uuid.UUID | None
    previous_deadline_at: datetime
    requested_deadline_at: datetime
    reason: str
    status: str
    reviewed_by_user_id: uuid.UUID | None
    review_reason: str | None
    reviewed_at: datetime | None
    created_at: datetime


class OrderDeadlineChangeCreateRequest(BaseModel):
    requested_deadline_at: datetime
    reason: str = Field(min_length=5, max_length=1000)


class OrderDeadlineChangeReviewRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    review_reason: str | None = Field(default=None, max_length=1000)


class OrderCancellationRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    requested_by_user_id: uuid.UUID | None
    actor_role: str
    reason: str
    status: str
    reviewed_by_user_id: uuid.UUID | None
    review_reason: str | None
    reviewed_at: datetime | None
    created_at: datetime


class OrderCancellationCreateRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1500)


class OrderCancellationReviewRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    review_reason: str = Field(min_length=3, max_length=1500)


class OrderDisputePublicResponse(BaseModel):
    """Dispute view for clients and vendors — excludes admin_notes."""

    id: uuid.UUID
    opened_by_user_id: uuid.UUID | None
    opened_by_role: str
    reason: str
    description: str
    status: str
    resolution_summary: str | None
    resolved_at: datetime | None
    created_at: datetime


class OrderDisputeAdminResponse(OrderDisputePublicResponse):
    admin_notes: str | None
    resolved_by_user_id: uuid.UUID | None


class OrderDisputeCreateRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=3000)


class OrderDisputeResolveRequest(BaseModel):
    status: DisputeStatus
    resolution_summary: str = Field(min_length=5, max_length=3000)
    admin_notes: str | None = Field(default=None, max_length=3000)
    restore_order_status: OrderStatus | None = None


class OrderLogisticsHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    previous_status: str
    new_status: str
    notes: str | None
    proof_ref: str | None
    created_at: datetime


class OrderLogisticsClientResponse(BaseModel):
    id: uuid.UUID
    status: str
    pickup_address: str | None
    pickup_contact_name: str | None
    pickup_contact_phone: str | None
    preferred_pickup_window: str | None
    material_description: str | None
    special_instructions: str | None
    assigned_handler_name: str | None
    assigned_handler_contact: str | None
    pickup_proof_ref: str | None
    delivery_proof_ref: str | None
    picked_up_at: datetime | None
    received_by_writer_at: datetime | None
    delivered_at: datetime | None
    updated_at: datetime
    history: list[OrderLogisticsHistoryResponse] = Field(default_factory=list)


class OrderLogisticsVendorResponse(BaseModel):
    """Redacts pickup address/contact unless logistics requires physical handling."""

    id: uuid.UUID
    status: str
    pickup_address: str | None = None
    pickup_contact_name: str | None = None
    pickup_contact_phone: str | None = None
    preferred_pickup_window: str | None
    material_description: str | None
    special_instructions: str | None
    assigned_handler_name: str | None
    pickup_proof_ref: str | None
    delivery_proof_ref: str | None
    picked_up_at: datetime | None
    received_by_writer_at: datetime | None
    delivered_at: datetime | None
    updated_at: datetime
    history: list[OrderLogisticsHistoryResponse] = Field(default_factory=list)


class OrderLogisticsAdminResponse(OrderLogisticsClientResponse):
    pass


class ClientLogisticsUpdateRequest(BaseModel):
    request_pickup: bool = True
    pickup_address: str = Field(min_length=5, max_length=1000)
    pickup_contact_name: str = Field(min_length=2, max_length=120)
    pickup_contact_phone: str = Field(min_length=6, max_length=32)
    preferred_pickup_window: str | None = Field(default=None, max_length=120)
    material_description: str = Field(min_length=3, max_length=1500)
    special_instructions: str | None = Field(default=None, max_length=1500)


class AdminLogisticsUpdateRequest(BaseModel):
    status: LogisticsStatus
    assigned_handler_name: str | None = Field(default=None, max_length=120)
    assigned_handler_contact: str | None = Field(default=None, max_length=64)
    pickup_proof_ref: str | None = Field(default=None, max_length=255)
    delivery_proof_ref: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)


class OrderInternalNoteCreateRequest(BaseModel):
    note: str = Field(min_length=2, max_length=3000)


class OrderInternalNoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    author_user_id: uuid.UUID | None
    note: str
    created_at: datetime


class OrderProgressUpdateRequest(BaseModel):
    progress_percentage: int = Field(ge=0, le=100)
    notes: str | None = Field(default=None, max_length=1000)


class OrderActionReasonRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1500)


class OrderRevisionRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=2000)


class AdminOrderStatusChangeRequest(BaseModel):
    new_status: OrderStatus
    reason: str = Field(min_length=5, max_length=2000)


class OrderSummaryBase(BaseModel):
    id: uuid.UUID
    order_number: str
    quotation_request_id: uuid.UUID
    accepted_quotation_id: uuid.UUID
    client_user_id: uuid.UUID
    vendor_profile_id: uuid.UUID
    service_category_id: uuid.UUID
    service_name: str | None = None
    client_display_name: str | None = None
    vendor_display_name: str | None = None
    title: str
    subject: str | None
    work_mode: str
    currency: str
    agreed_amount: Decimal
    status: str
    payment_status: str = "PENDING"
    service_city: str | None = None
    service_pin_code: str | None = None
    progress_percentage: int
    agreed_deadline_at: datetime
    is_overdue: bool
    logistics_status: str | None = None
    conversation_reference_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class OrderVendorSummaryResponse(OrderSummaryBase):
    writer_expected_earnings: Decimal
    platform_commission_amount: Decimal


class OrderAdminSummaryResponse(OrderSummaryBase):
    platform_commission_amount: Decimal
    writer_expected_earnings: Decimal


class OrderDetailBase(OrderSummaryBase):
    requirements_snapshot: dict[str, Any]
    pricing_snapshot: dict[str, Any]
    started_at: datetime | None
    submitted_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    conversation_channels: list[str]
    status_history: list[OrderStatusHistoryResponse] = Field(default_factory=list)
    milestones: list[OrderMilestoneResponse] = Field(default_factory=list)
    deadline_changes: list[OrderDeadlineChangeResponse] = Field(default_factory=list)
    cancellation_requests: list[OrderCancellationRequestResponse] = Field(default_factory=list)


class ClientOrderResponse(OrderDetailBase):
    disputes: list[OrderDisputePublicResponse] = Field(default_factory=list)
    logistics: OrderLogisticsClientResponse | None = None


class VendorOrderResponse(OrderDetailBase):
    platform_commission_amount: Decimal
    writer_expected_earnings: Decimal
    disputes: list[OrderDisputePublicResponse] = Field(default_factory=list)
    logistics: OrderLogisticsVendorResponse | None = None


class AdminOrderResponse(OrderDetailBase):
    platform_commission_amount: Decimal
    writer_expected_earnings: Decimal
    disputes: list[OrderDisputeAdminResponse] = Field(default_factory=list)
    logistics: OrderLogisticsAdminResponse | None = None
    internal_notes: list[OrderInternalNoteResponse] = Field(default_factory=list)


class OrderListClientResponse(BaseModel):
    items: list[OrderSummaryBase]
    total: int
    page: int
    page_size: int


class OrderListVendorResponse(BaseModel):
    items: list[OrderVendorSummaryResponse]
    total: int
    page: int
    page_size: int


class AdminOrderStats(BaseModel):
    total_orders: int
    active_orders: int
    completed_orders: int
    cancelled_orders: int
    disputed_orders: int
    overdue_orders: int
    pending_cancellations: int
    awaiting_material: int


class OrderListAdminResponse(BaseModel):
    items: list[OrderAdminSummaryResponse]
    total: int
    page: int
    page_size: int
    stats: AdminOrderStats


__all__ = [
    "AdminLogisticsUpdateRequest",
    "AdminOrderResponse",
    "AdminOrderStats",
    "AdminOrderStatusChangeRequest",
    "ClientLogisticsUpdateRequest",
    "ClientOrderResponse",
    "DisputeStatus",
    "LogisticsStatus",
    "OrderActionReasonRequest",
    "OrderAdminSummaryResponse",
    "OrderCancellationCreateRequest",
    "OrderCancellationRequestResponse",
    "OrderCancellationReviewRequest",
    "OrderDeadlineChangeCreateRequest",
    "OrderDeadlineChangeResponse",
    "OrderDeadlineChangeReviewRequest",
    "OrderDisputeAdminResponse",
    "OrderDisputeCreateRequest",
    "OrderDisputePublicResponse",
    "OrderDisputeResolveRequest",
    "OrderInternalNoteCreateRequest",
    "OrderInternalNoteResponse",
    "OrderListAdminResponse",
    "OrderListClientResponse",
    "OrderListVendorResponse",
    "OrderLogisticsAdminResponse",
    "OrderLogisticsClientResponse",
    "OrderLogisticsHistoryResponse",
    "OrderLogisticsVendorResponse",
    "OrderMilestoneCreateRequest",
    "OrderMilestoneResponse",
    "OrderMilestoneUpdateRequest",
    "OrderProgressUpdateRequest",
    "OrderRevisionRequest",
    "OrderStatus",
    "OrderStatusHistoryResponse",
    "OrderSummaryBase",
    "OrderVendorSummaryResponse",
    "ReviewDecisionStatus",
    "VendorOrderResponse",
]
