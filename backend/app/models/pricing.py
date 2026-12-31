"""Phase 5 Pricing Engine, Quotation Request, Versioned Quote, and Policy ORM models.

All monetary values use exact Numeric(12, 2) / Decimal precision — never float.
Policy scope architecture supports future Notes Marketplace without coupling or
modifying writer quotation workflows.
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
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(UTC)


class PricingModel(enum.StrEnum):
    FIXED = "FIXED"
    PER_PAGE = "PER_PAGE"
    PER_WORD = "PER_WORD"
    PER_HOUR = "PER_HOUR"
    CUSTOM_QUOTE = "CUSTOM_QUOTE"


class WorkMode(enum.StrEnum):
    DIGITAL = "DIGITAL"
    HANDWRITTEN = "HANDWRITTEN"
    BOTH = "BOTH"


class ComplexityLevel(enum.StrEnum):
    BASIC = "BASIC"
    INTERMEDIATE = "INTERMEDIATE"
    ADVANCED = "ADVANCED"
    EXPERT = "EXPERT"


class PolicyScope(enum.StrEnum):
    """Separates writer quotation pricing from future Notes Marketplace pricing."""

    WRITER_QUOTATION = "WRITER_QUOTATION"
    NOTES_MARKETPLACE = "NOTES_MARKETPLACE"


class QuotationRequestStatus(enum.StrEnum):
    REQUESTED = "REQUESTED"
    QUOTED = "QUOTED"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class QuotationStatus(enum.StrEnum):
    PENDING = "PENDING"
    SUPERSEDED = "SUPERSEDED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    WITHDRAWN = "WITHDRAWN"


class ServiceCategory(Base):
    """Admin-managed approved academic-support service category."""

    __tablename__ = "service_categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_pricing_model: Mapped[str] = mapped_column(String(32), nullable=False)
    allowed_pricing_models: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    pricing_unit: Mapped[str] = mapped_column(String(32), default="project", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class PlatformPricingPolicy(Base):
    """Platform-wide pricing guardrails and commission policy keyed by policy_scope."""

    __tablename__ = "platform_pricing_policies"
    __table_args__ = (
        CheckConstraint("min_price >= 0", name="ck_platform_policy_min_price_nonneg"),
        CheckConstraint("max_price >= min_price", name="ck_platform_policy_max_gte_min"),
        CheckConstraint(
            "commission_rate_pct >= 0 AND commission_rate_pct <= 50",
            name="ck_platform_policy_commission_bounds",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    policy_scope: Mapped[str] = mapped_column(
        String(40),
        unique=True,
        index=True,
        default=PolicyScope.WRITER_QUOTATION.value,
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    min_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("50.00"), nullable=False
    )
    max_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("250000.00"), nullable=False
    )
    commission_rate_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("10.00"), nullable=False
    )
    max_urgency_surcharge_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("50.00"), nullable=False
    )
    max_complexity_surcharge_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("100.00"), nullable=False
    )
    max_discount_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("30.00"), nullable=False
    )
    enabled_pricing_models: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: [m.value for m in PricingModel],
        nullable=False,
    )
    default_quote_validity_hours: Mapped[int] = mapped_column(Integer, default=72, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class PricingAuditLog(Base):
    """Immutable audit log for admin pricing policy and service category changes."""

    __tablename__ = "pricing_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    entity_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_values: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    new_values: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )


class VendorServicePricing(Base):
    """Writer-specific pricing configuration for an approved service category."""

    __tablename__ = "vendor_service_pricings"
    __table_args__ = (
        UniqueConstraint(
            "vendor_profile_id",
            "service_category_id",
            "work_mode",
            name="uq_vendor_service_pricing_profile_cat_mode",
        ),
        CheckConstraint("base_price >= 0", name="ck_vendor_pricing_base_nonneg"),
        CheckConstraint("rate_per_unit >= 0", name="ck_vendor_pricing_rate_nonneg"),
        CheckConstraint("minimum_order_amount >= 0", name="ck_vendor_pricing_min_order_nonneg"),
        Index("ix_vendor_service_pricing_lookup", "vendor_profile_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    service_category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_categories.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    subject: Mapped[str | None] = mapped_column(String(100), nullable=True)
    work_mode: Mapped[str] = mapped_column(String(24), default=WorkMode.BOTH.value, nullable=False)
    pricing_model: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    base_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    rate_per_unit: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    minimum_order_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    # Percentage surcharges keyed by complexity level (e.g. {"INTERMEDIATE": "15.00"})
    complexity_surcharges: Mapped[dict[str, str]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    # Percentage surcharges keyed by urgency bucket (e.g. {"UNDER_24H": "30.00"})
    urgency_surcharges: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    custom_pricing_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    service_category: Mapped[ServiceCategory] = relationship()


class QuotationRequest(Base):
    """Client quotation request directed to a specific writer and service."""

    __tablename__ = "quotation_requests"
    __table_args__ = (
        Index("ix_quotation_requests_client_status", "client_user_id", "status"),
        Index("ix_quotation_requests_vendor_status", "vendor_profile_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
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
    vendor_service_pricing_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_service_pricings.id", ondelete="SET NULL"),
        nullable=True,
    )
    service_category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_categories.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    writing_language: Mapped[str | None] = mapped_column(
        String(24), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(100), nullable=True)
    work_mode: Mapped[str] = mapped_column(
        String(24), default=WorkMode.DIGITAL.value, nullable=False
    )
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    word_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_hours: Mapped[Decimal | None] = mapped_column(Numeric(7, 2), nullable=True)
    complexity_level: Mapped[str] = mapped_column(
        String(24), default=ComplexityLevel.INTERMEDIATE.value, nullable=False
    )
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    additional_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Phase 8 service-location snapshot (validated against active Indore service areas)
    service_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    service_area_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_areas.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    service_city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    service_state: Mapped[str | None] = mapped_column(String(80), nullable=True)
    service_pin_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    service_landmark: Mapped[str | None] = mapped_column(String(160), nullable=True)
    service_latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    service_longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)

    # Server-calculated estimate snapshot at submission time (immutable)
    estimated_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=QuotationRequestStatus.REQUESTED.value, index=True, nullable=False
    )
    accepted_quote_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    # Prevents accidental duplicate submissions from the same client
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    service_category: Mapped[ServiceCategory] = relationship()
    quotations: Mapped[list[Quotation]] = relationship(
        back_populates="request",
        order_by="Quotation.version_number.desc()",
    )
    status_history: Mapped[list[QuotationStatusHistory]] = relationship(
        back_populates="request",
        order_by="QuotationStatusHistory.created_at.desc()",
    )


class Quotation(Base):
    """Immutable versioned quotation snapshot issued by a vendor."""

    __tablename__ = "quotations"
    __table_args__ = (
        UniqueConstraint(
            "quotation_request_id",
            "version_number",
            name="uq_quotations_request_version",
        ),
        CheckConstraint("client_total_payable >= 0", name="ck_quotations_total_nonneg"),
        CheckConstraint("writer_expected_earnings >= 0", name="ck_quotations_earnings_nonneg"),
        Index("ix_quotations_status_valid_until", "status", "valid_until"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quotation_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotation_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    vendor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    pricing_model: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)

    # Exact Decimal financial breakdown snapshot (never mutated by later policy edits)
    base_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantity_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    complexity_charge: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    urgency_charge: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    additional_charge: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    platform_commission_rate_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    platform_commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    writer_expected_earnings: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    client_total_payable: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    breakdown_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    pricing_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=QuotationStatus.PENDING.value, index=True, nullable=False
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    request: Mapped[QuotationRequest] = relationship(back_populates="quotations")


class QuotationStatusHistory(Base):
    """Immutable history of status transitions for quotation requests and quotes."""

    __tablename__ = "quotation_status_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quotation_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotation_requests.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    quotation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("quotations.id", ondelete="RESTRICT"),
        nullable=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    request: Mapped[QuotationRequest] = relationship(back_populates="status_history")
