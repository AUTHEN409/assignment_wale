"""Phase 6 Order Management, Milestones, Deadlines, Cancellations, Disputes & Logistics models.

Preserves immutable quotation pricing snapshots and prepares conversation_reference_id
for future Phase 7 messaging without implementing chat or payments in Phase 6.
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(UTC)


class OrderStatus(enum.StrEnum):
    CONFIRMED = "CONFIRMED"
    AWAITING_MATERIAL = "AWAITING_MATERIAL"
    MATERIAL_PICKUP_SCHEDULED = "MATERIAL_PICKUP_SCHEDULED"
    MATERIAL_IN_TRANSIT = "MATERIAL_IN_TRANSIT"
    MATERIAL_RECEIVED = "MATERIAL_RECEIVED"
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    COMPLETED = "COMPLETED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"
    DISPUTED = "DISPUTED"


class LogisticsStatus(enum.StrEnum):
    NOT_REQUIRED = "NOT_REQUIRED"
    REQUESTED = "REQUESTED"
    SCHEDULED = "SCHEDULED"
    PICKED_UP = "PICKED_UP"
    IN_TRANSIT = "IN_TRANSIT"
    RECEIVED_BY_WRITER = "RECEIVED_BY_WRITER"
    RETURN_REQUESTED = "RETURN_REQUESTED"
    RETURN_SCHEDULED = "RETURN_SCHEDULED"
    RETURN_IN_TRANSIT = "RETURN_IN_TRANSIT"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ReviewDecisionStatus(enum.StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class DisputeStatus(enum.StrEnum):
    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class Order(Base):
    """Core Order entity created automatically from a valid accepted quotation."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "progress_percentage >= 0 AND progress_percentage <= 100",
            name="ck_orders_progress_bounds",
        ),
        CheckConstraint("agreed_amount >= 0", name="ck_orders_agreed_amount_nonneg"),
        Index("ix_orders_client_status", "client_user_id", "status"),
        Index("ix_orders_vendor_status", "vendor_profile_id", "status"),
        Index("ix_orders_status_deadline", "status", "agreed_deadline_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    quotation_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotation_requests.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    # DB-level uniqueness guarantees 1 accepted quotation -> at most 1 order.
    accepted_quotation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotations.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    client_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    service_category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_categories.id", ondelete="RESTRICT"),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(100), nullable=True)
    writing_language: Mapped[str | None] = mapped_column(
        String(24), index=True, nullable=True
    )
    work_mode: Mapped[str] = mapped_column(String(24), nullable=False)
    requirements_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    pricing_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    agreed_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    platform_commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    writer_expected_earnings: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    status: Mapped[str] = mapped_column(
        String(40), default=OrderStatus.CONFIRMED.value, index=True, nullable=False
    )
    payment_status: Mapped[str] = mapped_column(
        String(24), default="PENDING", index=True, nullable=False
    )
    progress_percentage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Service location snapshot (Indore-only eligibility validated on backend)
    service_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    service_area_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_areas.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    service_area: Mapped[str | None] = mapped_column(String(120), nullable=True)
    service_city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    service_state: Mapped[str | None] = mapped_column(String(80), nullable=True)
    service_pin_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    service_landmark: Mapped[str | None] = mapped_column(String(160), nullable=True)
    service_latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    service_longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    # Explicit per-order admin service-area exception (never global)
    service_area_exception_approved: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    service_area_exception_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    service_area_exception_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    service_area_exception_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    agreed_deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Phase 7 communication integration hook (no chat implemented in Phase 6).
    conversation_reference_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), unique=True, default=uuid.uuid4, nullable=False
    )
    conversation_channels: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["CLIENT_VENDOR_ADMIN_GROUP", "ADMIN_CLIENT", "ADMIN_VENDOR"],
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    status_history: Mapped[list[OrderStatusHistory]] = relationship(
        back_populates="order", order_by="OrderStatusHistory.created_at.desc()"
    )
    milestones: Mapped[list[OrderMilestone]] = relationship(
        back_populates="order", order_by="OrderMilestone.sort_order.asc()"
    )
    deadline_changes: Mapped[list[OrderDeadlineChange]] = relationship(
        back_populates="order", order_by="OrderDeadlineChange.created_at.desc()"
    )
    cancellation_requests: Mapped[list[OrderCancellationRequest]] = relationship(
        back_populates="order", order_by="OrderCancellationRequest.created_at.desc()"
    )
    disputes: Mapped[list[OrderDispute]] = relationship(
        back_populates="order", order_by="OrderDispute.created_at.desc()"
    )
    logistics: Mapped[OrderLogistics | None] = relationship(
        back_populates="order", uselist=False
    )
    internal_notes: Mapped[list[OrderInternalNote]] = relationship(
        back_populates="order", order_by="OrderInternalNote.created_at.desc()"
    )


class OrderStatusHistory(Base):
    """Immutable audit trail for order status transitions."""

    __tablename__ = "order_status_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(40), nullable=False)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    order: Mapped[Order] = relationship(back_populates="status_history")


class OrderMilestone(Base):
    __tablename__ = "order_milestones"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    order: Mapped[Order] = relationship(back_populates="milestones")


class OrderDeadlineChange(Base):
    """Controlled deadline extension request/approval preserving previous deadline."""

    __tablename__ = "order_deadline_changes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    previous_deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    requested_deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=ReviewDecisionStatus.PENDING.value, nullable=False
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    order: Mapped[Order] = relationship(back_populates="deadline_changes")


class OrderCancellationRequest(Base):
    __tablename__ = "order_cancellation_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=ReviewDecisionStatus.PENDING.value, nullable=False
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    order: Mapped[Order] = relationship(back_populates="cancellation_requests")


class OrderDispute(Base):
    __tablename__ = "order_disputes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    opened_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    opened_by_role: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=DisputeStatus.OPEN.value, index=True, nullable=False
    )
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Admin-only private dispute notes (never exposed to clients or vendors)
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    order: Mapped[Order] = relationship(back_populates="disputes")


class OrderLogistics(Base):
    """Physical material pickup/delivery coordination with role-gated address visibility."""

    __tablename__ = "order_logistics"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32), default=LogisticsStatus.NOT_REQUIRED.value, index=True, nullable=False
    )
    pickup_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    pickup_contact_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    pickup_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    preferred_pickup_window: Mapped[str | None] = mapped_column(String(120), nullable=True)
    material_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    special_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)

    assigned_handler_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    assigned_handler_contact: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Proof references reserved for future secure file integration (no uploads in Phase 6).
    pickup_proof_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    delivery_proof_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)

    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_by_writer_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    order: Mapped[Order] = relationship(back_populates="logistics")
    history: Mapped[list[OrderLogisticsHistory]] = relationship(
        back_populates="logistics", order_by="OrderLogisticsHistory.created_at.desc()"
    )


class OrderLogisticsHistory(Base):
    __tablename__ = "order_logistics_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    logistics_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("order_logistics.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    proof_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    logistics: Mapped[OrderLogistics] = relationship(back_populates="history")


class OrderInternalNote(Base):
    """Strictly ADMIN-only internal notes — never exposed to clients or vendors."""

    __tablename__ = "order_internal_notes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    order: Mapped[Order] = relationship(back_populates="internal_notes")
