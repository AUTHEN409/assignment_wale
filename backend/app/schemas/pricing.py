"""Pydantic v2 schemas for Phase 5 Pricing Policies, Vendor Pricing, and Quotations."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

PricingModelLiteral = Literal["FIXED", "PER_PAGE", "PER_WORD", "PER_HOUR", "CUSTOM_QUOTE"]
WorkModeLiteral = Literal["DIGITAL", "HANDWRITTEN", "BOTH"]
RequestWorkModeLiteral = Literal["DIGITAL", "HANDWRITTEN"]
ComplexityLiteral = Literal["BASIC", "INTERMEDIATE", "ADVANCED", "EXPERT"]
PolicyScopeLiteral = Literal["WRITER_QUOTATION", "NOTES_MARKETPLACE"]


# ---------------------------------------------------------------------------
# Service Categories & Policies
# ---------------------------------------------------------------------------
class ServiceCategoryCreate(BaseModel):
    slug: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    name: str = Field(..., min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    default_pricing_model: PricingModelLiteral = "PER_PAGE"
    allowed_pricing_models: list[PricingModelLiteral] = Field(
        default_factory=lambda: ["FIXED", "PER_PAGE", "PER_WORD", "PER_HOUR", "CUSTOM_QUOTE"]
    )
    pricing_unit: str = Field(default="page", min_length=1, max_length=32)
    is_active: bool = True


class ServiceCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    default_pricing_model: PricingModelLiteral | None = None
    allowed_pricing_models: list[PricingModelLiteral] | None = None
    pricing_unit: str | None = Field(default=None, min_length=1, max_length=32)
    is_active: bool | None = None


class ServiceCategoryResponse(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str | None
    default_pricing_model: str
    allowed_pricing_models: list[str]
    pricing_unit: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PlatformPolicyUpdate(BaseModel):
    currency: str = Field(default="INR", min_length=3, max_length=3)
    min_price: Decimal = Field(..., ge=0)
    max_price: Decimal = Field(..., ge=0)
    commission_rate_pct: Decimal = Field(..., ge=0, le=50)
    max_urgency_surcharge_pct: Decimal = Field(..., ge=0, le=200)
    max_complexity_surcharge_pct: Decimal = Field(..., ge=0, le=300)
    max_discount_pct: Decimal = Field(..., ge=0, le=80)
    enabled_pricing_models: list[PricingModelLiteral] = Field(..., min_length=1)
    default_quote_validity_hours: int = Field(default=72, ge=1, le=720)
    is_active: bool = True
    reason: str | None = Field(default=None, max_length=1000)

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, value: str) -> str:
        return value.strip().upper()


class PlatformPolicyResponse(BaseModel):
    id: uuid.UUID
    policy_scope: str
    currency: str
    min_price: Decimal
    max_price: Decimal
    commission_rate_pct: Decimal
    max_urgency_surcharge_pct: Decimal
    max_complexity_surcharge_pct: Decimal
    max_discount_pct: Decimal
    enabled_pricing_models: list[str]
    default_quote_validity_hours: int
    is_active: bool
    updated_by_user_id: uuid.UUID | None
    updated_at: datetime


class PricingAuditLogResponse(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    entity_type: str
    entity_id: str
    action: str
    previous_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    reason: str | None
    created_at: datetime


# ---------------------------------------------------------------------------
# Vendor Service Pricing
# ---------------------------------------------------------------------------
class VendorServicePricingCreate(BaseModel):
    service_category_id: uuid.UUID
    subject: str | None = Field(default=None, max_length=100)
    work_mode: WorkModeLiteral = "BOTH"
    pricing_model: PricingModelLiteral = "PER_PAGE"
    base_price: Decimal = Field(default=Decimal("0.00"), ge=0)
    rate_per_unit: Decimal = Field(default=Decimal("0.00"), ge=0)
    minimum_order_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    complexity_surcharges: dict[str, Decimal] = Field(default_factory=dict)
    urgency_surcharges: dict[str, Decimal] = Field(default_factory=dict)
    custom_pricing_notes: str | None = Field(default=None, max_length=1500)
    is_active: bool = True


class VendorServicePricingUpdate(BaseModel):
    subject: str | None = Field(default=None, max_length=100)
    pricing_model: PricingModelLiteral | None = None
    base_price: Decimal | None = Field(default=None, ge=0)
    rate_per_unit: Decimal | None = Field(default=None, ge=0)
    minimum_order_amount: Decimal | None = Field(default=None, ge=0)
    complexity_surcharges: dict[str, Decimal] | None = None
    urgency_surcharges: dict[str, Decimal] | None = None
    custom_pricing_notes: str | None = Field(default=None, max_length=1500)
    is_active: bool | None = None


class VendorServicePricingResponse(BaseModel):
    id: uuid.UUID
    vendor_profile_id: uuid.UUID
    service_category_id: uuid.UUID
    service_name: str | None = None
    service_slug: str | None = None
    pricing_unit: str | None = None
    subject: str | None
    work_mode: str
    pricing_model: str
    currency: str
    base_price: Decimal
    rate_per_unit: Decimal
    minimum_order_amount: Decimal
    complexity_surcharges: dict[str, str]
    urgency_surcharges: dict[str, str]
    custom_pricing_notes: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Price Estimation
# ---------------------------------------------------------------------------
class PriceEstimateRequest(BaseModel):
    vendor_id: uuid.UUID
    service_category_id: uuid.UUID
    work_mode: RequestWorkModeLiteral = "DIGITAL"
    page_count: int | None = Field(default=None, ge=1, le=5000)
    word_count: int | None = Field(default=None, ge=1, le=500000)
    estimated_hours: Decimal | None = Field(default=None, gt=0, le=500)
    complexity_level: ComplexityLiteral = "INTERMEDIATE"
    deadline_at: datetime


class PriceEstimateResponse(BaseModel):
    estimate_available: bool
    pricing_model: str
    currency: str
    urgency_bucket: str
    base_amount: Decimal
    quantity_amount: Decimal
    complexity_charge: Decimal
    urgency_charge: Decimal
    additional_charge: Decimal
    discount_amount: Decimal
    subtotal_amount: Decimal
    platform_commission_rate_pct: Decimal
    platform_commission_amount: Decimal
    writer_expected_earnings: Decimal
    client_total_payable: Decimal


# ---------------------------------------------------------------------------
# Quotations
# ---------------------------------------------------------------------------
class QuotationRequestCreate(BaseModel):
    vendor_id: uuid.UUID
    service_category_id: uuid.UUID
    title: str = Field(..., min_length=3, max_length=200)
    subject: str | None = Field(default=None, max_length=100)
    work_mode: RequestWorkModeLiteral = "DIGITAL"
    page_count: int | None = Field(default=None, ge=1, le=5000)
    word_count: int | None = Field(default=None, ge=1, le=500000)
    estimated_hours: Decimal | None = Field(default=None, gt=0, le=500)
    complexity_level: ComplexityLiteral = "INTERMEDIATE"
    deadline_at: datetime
    additional_instructions: str | None = Field(default=None, max_length=4000)
    writing_language: Literal["HINDI", "ENGLISH"]
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=120)

    # Required actual service location (Indore-only eligibility validated server-side)
    service_address: str = Field(..., min_length=5, max_length=500)
    service_city: str = Field(..., min_length=2, max_length=80)
    service_state: str = Field(..., min_length=2, max_length=80)
    service_pin_code: str = Field(..., pattern=r"^\d{6}$")
    service_landmark: str | None = Field(default=None, max_length=160)
    service_latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    service_longitude: Decimal | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> QuotationRequestCreate:
        has_lat = self.service_latitude is not None
        has_lng = self.service_longitude is not None
        if has_lat != has_lng:
            raise ValueError(
                "Both service_latitude and service_longitude must be provided together."
            )
        return self


class VendorQuoteCreate(BaseModel):
    pricing_model: PricingModelLiteral = "CUSTOM_QUOTE"
    base_price: Decimal = Field(..., ge=0)
    rate_per_unit: Decimal = Field(default=Decimal("0.00"), ge=0)
    page_count: int | None = Field(default=None, ge=1, le=5000)
    word_count: int | None = Field(default=None, ge=1, le=500000)
    estimated_hours: Decimal | None = Field(default=None, gt=0, le=500)
    complexity_surcharge_pct: Decimal | None = Field(default=None, ge=0)
    urgency_surcharge_pct: Decimal | None = Field(default=None, ge=0)
    additional_charge: Decimal = Field(default=Decimal("0.00"), ge=0)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    valid_hours: int = Field(default=72, ge=1, le=720)
    breakdown_notes: str | None = Field(default=None, max_length=2500)


class QuotationActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class QuotationResponse(BaseModel):
    id: uuid.UUID
    quotation_request_id: uuid.UUID
    vendor_profile_id: uuid.UUID
    version_number: int
    pricing_model: str
    currency: str
    base_amount: Decimal
    quantity_amount: Decimal
    complexity_charge: Decimal
    urgency_charge: Decimal
    additional_charge: Decimal
    discount_amount: Decimal
    subtotal_amount: Decimal
    platform_commission_rate_pct: Decimal
    platform_commission_amount: Decimal
    writer_expected_earnings: Decimal
    client_total_payable: Decimal
    breakdown_notes: str | None
    pricing_snapshot: dict[str, Any]
    valid_until: datetime
    status: str
    accepted_at: datetime | None
    rejected_at: datetime | None
    created_at: datetime


class QuotationStatusHistoryResponse(BaseModel):
    id: uuid.UUID
    quotation_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    previous_status: str
    new_status: str
    reason: str | None
    created_at: datetime


class QuotationRequestResponse(BaseModel):
    id: uuid.UUID
    client_user_id: uuid.UUID
    vendor_profile_id: uuid.UUID
    vendor_display_name: str | None = None
    service_category_id: uuid.UUID
    service_name: str | None = None
    title: str
    subject: str | None
    work_mode: str
    page_count: int | None
    word_count: int | None
    estimated_hours: Decimal | None
    complexity_level: str
    deadline_at: datetime
    additional_instructions: str | None
    writing_language: str | None = None
    service_address: str | None = None
    service_area_id: uuid.UUID | None = None
    service_city: str | None = None
    service_state: str | None = None
    service_pin_code: str | None = None
    service_landmark: str | None = None
    service_latitude: Decimal | None = None
    service_longitude: Decimal | None = None
    estimated_snapshot: dict[str, Any] | None
    status: str
    accepted_quote_id: uuid.UUID | None
    quotations: list[QuotationResponse] = Field(default_factory=list)
    status_history: list[QuotationStatusHistoryResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AdminQuotationStatsResponse(BaseModel):
    total_requests: int
    requested_count: int
    quoted_count: int
    accepted_count: int
    rejected_count: int
    expired_count: int
    total_accepted_value: Decimal
    total_expected_commission: Decimal
    currency: str


class PaginatedAdminQuotationsResponse(BaseModel):
    items: list[QuotationRequestResponse]
    total: int
    page: int
    page_size: int
    stats: AdminQuotationStatsResponse
