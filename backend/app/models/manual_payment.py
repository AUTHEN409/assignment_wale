"""Phase 8 (Revised) Manual Payment Management SQLAlchemy models.

NO online payment gateways, NO Razorpay, NO automatic payment approval.
All payments are verified and approved/rejected explicitly by an ADMIN.
All monetary values use Numeric(12, 2) / Decimal.
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime
from decimal import Decimal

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
    return datetime.now(UTC)


class ManualPaymentMethod(enum.StrEnum):
    UPI = "UPI"
    BANK_TRANSFER = "BANK_TRANSFER"
    CASH = "CASH"


class ManualPaymentStatus(enum.StrEnum):
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    SUCCEEDED = "SUCCEEDED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ManualPaymentSettings(Base):
    """Admin-configurable manual payment instructions (no hardcoded bank/UPI details)."""

    __tablename__ = "manual_payment_settings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    upi_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    upi_display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    bank_account_holder: Mapped[str | None] = mapped_column(String(160), nullable=True)
    bank_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    bank_account_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bank_ifsc: Mapped[str | None] = mapped_column(String(20), nullable=True)
    upi_qr_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    accepted_methods: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: [ManualPaymentMethod.UPI.value, ManualPaymentMethod.BANK_TRANSFER.value],
        nullable=False,
    )
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class ManualPayment(Base):
    """Manual payment submission/attempt linked to an immutable agreed Order amount."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
        Index("ix_payments_order_status", "order_id", "status"),
        Index("ix_payments_client_created", "client_user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    client_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    payment_method: Mapped[str] = mapped_column(String(24), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)

    # Transaction reference unique where provided (allows retries with new ref after rejection)
    transaction_reference: Mapped[str | None] = mapped_column(
        String(120), unique=True, index=True, nullable=True
    )
    payment_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    client_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Private receipt proof stored via existing StorageBackend (storage_key NEVER exposed)
    proof_storage_key: Mapped[str | None] = mapped_column(String(320), unique=True, nullable=True)
    proof_filename: Mapped[str | None] = mapped_column(String(160), nullable=True)
    proof_mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    proof_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    proof_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)

    status: Mapped[str] = mapped_column(
        String(24), default=ManualPaymentStatus.SUBMITTED.value, index=True, nullable=False
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    status_history: Mapped[list[PaymentStatusHistory]] = relationship(
        back_populates="payment", order_by="PaymentStatusHistory.created_at.desc()"
    )


class PaymentStatusHistory(Base):
    """Immutable audit trail of every manual payment state transition."""

    __tablename__ = "payment_status_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    payment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("payments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(24), nullable=False)
    new_status: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    payment: Mapped[ManualPayment] = relationship(back_populates="status_history")
