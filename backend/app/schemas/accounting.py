"""Pydantic v2 schemas for Phase 9 Accounting, Vendor Payouts & Manual Refunds."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LedgerLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_id: uuid.UUID
    account_code: str | None = None
    direction: str
    amount: Decimal
    currency: str


class JournalEntryResponse(BaseModel):
    id: uuid.UUID
    entry_type: str
    idempotency_key: str
    order_id: uuid.UUID | None
    payment_id: uuid.UUID | None
    payout_id: uuid.UUID | None
    refund_id: uuid.UUID | None
    description: str
    created_at: datetime
    lines: list[LedgerLineResponse] = Field(default_factory=list)


class VendorPayoutAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_profile_id: uuid.UUID
    preferred_method: str
    upi_id: str | None
    account_holder_name: str | None
    bank_name: str | None
    account_number: str | None
    ifsc_code: str | None
    updated_at: datetime


class VendorPayoutAccountUpdateRequest(BaseModel):
    preferred_method: Literal["UPI", "BANK_TRANSFER"] = "UPI"
    upi_id: str | None = Field(default=None, max_length=120)
    account_holder_name: str | None = Field(default=None, max_length=160)
    bank_name: str | None = Field(default=None, max_length=120)
    account_number: str | None = Field(default=None, max_length=64)
    ifsc_code: str | None = Field(default=None, max_length=20)


class VendorPayoutCreateRequest(BaseModel):
    vendor_profile_id: uuid.UUID
    order_id: uuid.UUID | None = None
    amount: Decimal = Field(..., gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    payment_method: Literal["UPI", "BANK_TRANSFER"]
    transaction_reference: str = Field(..., min_length=6, max_length=120)
    payment_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


class VendorPayoutResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_profile_id: uuid.UUID
    vendor_display_name: str | None = None
    order_id: uuid.UUID | None
    amount: Decimal
    currency: str
    payment_method: str
    transaction_reference: str | None
    payment_date: datetime | None
    status: str
    processed_by_user_id: uuid.UUID | None
    notes: str | None
    paid_at: datetime | None
    created_at: datetime


class RecoveryHistoryItem(BaseModel):
    journal_entry_id: uuid.UUID
    entry_type: str
    order_id: uuid.UUID | None
    refund_id: uuid.UUID | None
    amount: Decimal
    currency: str
    description: str
    created_at: datetime


class WriterReceivableSummaryItem(BaseModel):
    vendor_profile_id: uuid.UUID
    vendor_display_name: str | None = None
    recoverable_balance: Decimal
    currency: str = "INR"


class WriterEarningsSummaryResponse(BaseModel):
    currency: str = "INR"
    total_earnings: Decimal
    pending_earnings: Decimal
    available_payout_balance: Decimal
    outstanding_recoverable_balance: Decimal = Decimal("0.00")
    recovered_from_future_earnings: Decimal = Decimal("0.00")
    paid_earnings: Decimal
    payout_account: VendorPayoutAccountResponse | None = None
    payouts: list[VendorPayoutResponse] = Field(default_factory=list)
    recovery_history: list[RecoveryHistoryItem] = Field(default_factory=list)


class ManualRefundCreateRequest(BaseModel):
    order_id: uuid.UUID
    payment_id: uuid.UUID
    amount: Decimal = Field(..., gt=0)
    payment_method: Literal["UPI", "BANK_TRANSFER"] = "UPI"
    reason: str = Field(..., min_length=5, max_length=1500)
    destination_type: Literal["ORIGINAL_SOURCE", "UPI", "BANK_TRANSFER"] = "ORIGINAL_SOURCE"
    destination_upi_id: str | None = Field(default=None, max_length=120)
    destination_account_holder: str | None = Field(default=None, max_length=160)
    destination_bank_name: str | None = Field(default=None, max_length=120)
    destination_account_number: str | None = Field(default=None, max_length=64)
    destination_ifsc_code: str | None = Field(default=None, max_length=20)
    destination_ownership_confirmed: bool = False


class RefundDestinationVerifyRequest(BaseModel):
    verification_note: str = Field(..., min_length=3, max_length=1000)


class ManualRefundMarkPaidRequest(BaseModel):
    transaction_reference: str = Field(..., min_length=6, max_length=120)
    review_reason: str | None = Field(default=None, max_length=1000)


class ManualRefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    payment_id: uuid.UUID
    amount: Decimal
    currency: str
    payment_method: str
    reason: str
    status: str
    transaction_reference: str | None
    destination_type: str | None = None
    destination_upi_masked: str | None = None
    destination_account_holder: str | None = None
    destination_bank_name: str | None = None
    destination_account_number_masked: str | None = None
    destination_ifsc_masked: str | None = None
    destination_ownership_confirmed: bool = False
    destination_verified: bool = False
    destination_verified_by_user_id: uuid.UUID | None = None
    destination_verified_at: datetime | None = None
    destination_verification_note: str | None = None
    reviewed_by_user_id: uuid.UUID | None
    review_reason: str | None
    reviewed_at: datetime | None
    paid_at: datetime | None
    created_at: datetime


class AdminFinanceSummaryResponse(BaseModel):
    currency: str = "INR"
    total_verified_revenue: Decimal
    platform_commission_revenue: Decimal
    client_funds_held: Decimal
    writer_payable_balance: Decimal
    writer_receivable_balance: Decimal = Decimal("0.00")
    total_writer_payouts: Decimal
    total_refunds_paid: Decimal
    pending_refund_requests: int
    writer_receivables: list[WriterReceivableSummaryItem] = Field(default_factory=list)
    recovery_history: list[RecoveryHistoryItem] = Field(default_factory=list)
    ledger_balanced: bool


class FinancialAuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_role: str
    action: str
    order_id: uuid.UUID | None
    payout_id: uuid.UUID | None
    refund_id: uuid.UUID | None
    detail: str | None
    created_at: datetime
