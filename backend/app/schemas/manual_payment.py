"""Pydantic v2 schemas for Phase 8 (Revised) Manual Payments & Location/Service Areas."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.manual_payment import ManualPaymentMethod, ManualPaymentStatus


class PublicPaymentInstructionsResponse(BaseModel):
    """Explicitly approved public payment instructions shown to clients (no admin IDs)."""

    is_enabled: bool
    is_configured: bool
    upi_id: str | None = None
    upi_display_name: str | None = None
    bank_account_holder: str | None = None
    bank_name: str | None = None
    bank_account_number: str | None = None
    bank_ifsc: str | None = None
    upi_qr_url: str | None = None
    accepted_methods: list[ManualPaymentMethod] = Field(default_factory=list)
    instructions: str | None = None


class AdminPaymentSettingsResponse(PublicPaymentInstructionsResponse):
    updated_at: datetime | None = None


class AdminPaymentSettingsUpdateRequest(BaseModel):
    is_enabled: bool = False
    upi_id: str | None = Field(default=None, max_length=120)
    upi_display_name: str | None = Field(default=None, max_length=120)
    bank_account_holder: str | None = Field(default=None, max_length=160)
    bank_name: str | None = Field(default=None, max_length=120)
    bank_account_number: str | None = Field(default=None, max_length=64)
    bank_ifsc: str | None = Field(default=None, max_length=20)
    upi_qr_url: str | None = Field(default=None, max_length=500)
    accepted_methods: list[ManualPaymentMethod] = Field(
        default_factory=lambda: [ManualPaymentMethod.UPI, ManualPaymentMethod.BANK_TRANSFER]
    )
    instructions: str | None = Field(default=None, max_length=3000)


class PaymentStatusHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_role: str
    previous_status: str
    new_status: str
    reason: str | None
    created_at: datetime


class ManualPaymentResponse(BaseModel):
    """Client/Admin manual payment record — NEVER exposes proof_storage_key."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    client_user_id: uuid.UUID
    order_number: str | None = None
    payment_method: ManualPaymentMethod
    amount: Decimal
    currency: str
    transaction_reference: str | None
    payment_date: datetime | None
    client_notes: str | None
    has_proof: bool = False
    proof_filename: str | None = None
    proof_mime_type: str | None = None
    proof_size_bytes: int | None = None
    status: ManualPaymentStatus
    reviewed_by_user_id: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    rejection_reason: str | None = None
    submitted_at: datetime
    created_at: datetime
    updated_at: datetime
    status_history: list[PaymentStatusHistoryResponse] = Field(default_factory=list)


class ManualPaymentListResponse(BaseModel):
    items: list[ManualPaymentResponse]
    total: int
    page: int
    page_size: int


class AdminRejectPaymentRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1500)


class AdminApprovePaymentRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)


# ---------------------------------------------------------------------------
# SERVICE AREA & LOCATION SCHEMAS
# ---------------------------------------------------------------------------


class ServiceAreaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    city: str
    state: str
    country: str
    pin_codes: list[str]
    pin_prefix: str | None
    center_latitude: Decimal | None
    center_longitude: Decimal | None
    radius_km: Decimal | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ServiceAreaCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    country: str = Field(default="India", min_length=2, max_length=80)
    pin_codes: list[str] = Field(default_factory=list)
    pin_prefix: str | None = Field(default=None, max_length=6)
    center_latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    center_longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    radius_km: Decimal | None = Field(default=None, gt=0, le=200)
    is_active: bool = True
    reason: str = Field(default="Admin configured service area.", min_length=3, max_length=1000)


class ServiceAreaUpdateRequest(BaseModel):
    pin_codes: list[str] | None = None
    pin_prefix: str | None = Field(default=None, max_length=6)
    radius_km: Decimal | None = Field(default=None, gt=0, le=200)
    is_active: bool | None = None
    reason: str = Field(min_length=5, max_length=1000)


class ServiceAddressValidateRequest(BaseModel):
    order_id: uuid.UUID | None = None
    address: str | None = Field(default=None, max_length=500)
    area: str | None = Field(default=None, max_length=120)
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    pin_code: str = Field(min_length=6, max_length=6)
    country: str = Field(default="India", min_length=2, max_length=80)
    landmark: str | None = Field(default=None, max_length=160)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class ServiceAddressValidateResponse(BaseModel):
    eligible: bool
    service_area_name: str | None = None
    exception_applied: bool = False
    city: str
    state: str
    pin_code: str
    message: str


class WriterServiceLocationUpdateRequest(BaseModel):
    service_city: str = Field(min_length=2, max_length=80)
    service_areas: list[str] = Field(default_factory=list)
    service_pin_codes: list[str] = Field(default_factory=list)
    service_latitude: float | None = Field(default=None, ge=-90, le=90)
    service_longitude: float | None = Field(default=None, ge=-180, le=180)
    accepts_in_person: bool = False
    accepts_remote: bool = True


class LocationAuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    service_area_id: uuid.UUID | None
    order_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    action: str
    reason: str | None
    metadata_json: dict[str, Any] | None
    created_at: datetime
