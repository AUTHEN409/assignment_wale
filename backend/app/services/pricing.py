"""Shared Phase 5 pricing & quotation helper services."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.pricing import (
    PlatformPricingPolicy,
    PolicyScope,
    PricingAuditLog,
    PricingModel,
    QuotationRequest,
    QuotationRequestStatus,
    QuotationStatus,
    QuotationStatusHistory,
    ServiceCategory,
    VendorServicePricing,
)
from app.models.profile import VendorProfile
from app.schemas.pricing import (
    QuotationRequestResponse,
    QuotationResponse,
    QuotationStatusHistoryResponse,
    VendorServicePricingResponse,
)
from app.services.pricing_engine import ensure_utc, to_money

DEFAULT_SERVICE_CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "tutoring",
        "name": "Tutoring",
        "description": "1-on-1 academic concept tutoring and guided problem solving.",
        "default_pricing_model": PricingModel.PER_HOUR.value,
        "allowed_pricing_models": [
            PricingModel.PER_HOUR.value,
            PricingModel.FIXED.value,
            PricingModel.CUSTOM_QUOTE.value,
        ],
        "pricing_unit": "hour",
    },
    {
        "slug": "editing",
        "name": "Editing",
        "description": "Structural and clarity editing for academic drafts.",
        "default_pricing_model": PricingModel.PER_WORD.value,
        "allowed_pricing_models": [
            PricingModel.PER_WORD.value,
            PricingModel.PER_PAGE.value,
            PricingModel.FIXED.value,
            PricingModel.CUSTOM_QUOTE.value,
        ],
        "pricing_unit": "word",
    },
    {
        "slug": "proofreading",
        "name": "Proofreading",
        "description": "Grammar, punctuation, and consistency checks.",
        "default_pricing_model": PricingModel.PER_WORD.value,
        "allowed_pricing_models": [
            PricingModel.PER_WORD.value,
            PricingModel.PER_PAGE.value,
            PricingModel.FIXED.value,
            PricingModel.CUSTOM_QUOTE.value,
        ],
        "pricing_unit": "word",
    },
    {
        "slug": "formatting",
        "name": "Formatting",
        "description": "APA/MLA/IEEE citation formatting and layout cleanup.",
        "default_pricing_model": PricingModel.PER_PAGE.value,
        "allowed_pricing_models": [
            PricingModel.PER_PAGE.value,
            PricingModel.FIXED.value,
            PricingModel.CUSTOM_QUOTE.value,
        ],
        "pricing_unit": "page",
    },
    {
        "slug": "typing",
        "name": "Typing",
        "description": "Accurate digital typing of notes and manuscripts.",
        "default_pricing_model": PricingModel.PER_PAGE.value,
        "allowed_pricing_models": [
            PricingModel.PER_PAGE.value,
            PricingModel.PER_WORD.value,
            PricingModel.FIXED.value,
            PricingModel.CUSTOM_QUOTE.value,
        ],
        "pricing_unit": "page",
    },
    {
        "slug": "transcription",
        "name": "Transcription",
        "description": "Lecture audio/video notes transcribed into structured text.",
        "default_pricing_model": PricingModel.PER_HOUR.value,
        "allowed_pricing_models": [
            PricingModel.PER_HOUR.value,
            PricingModel.FIXED.value,
            PricingModel.CUSTOM_QUOTE.value,
        ],
        "pricing_unit": "hour",
    },
    {
        "slug": "handwritten-notes",
        "name": "Handwritten Notes",
        "description": "Clean handwritten study notes and lab record formatting.",
        "default_pricing_model": PricingModel.PER_PAGE.value,
        "allowed_pricing_models": [
            PricingModel.PER_PAGE.value,
            PricingModel.FIXED.value,
            PricingModel.CUSTOM_QUOTE.value,
        ],
        "pricing_unit": "page",
    },
]


def get_or_create_policy(
    db: Session, scope: str = PolicyScope.WRITER_QUOTATION.value
) -> PlatformPricingPolicy:
    policy = db.scalar(
        select(PlatformPricingPolicy).where(PlatformPricingPolicy.policy_scope == scope)
    )
    if policy is None:
        policy = PlatformPricingPolicy(
            policy_scope=scope,
            currency="INR",
            min_price=Decimal("50.00"),
            max_price=Decimal("250000.00"),
            commission_rate_pct=Decimal("10.00"),
            max_urgency_surcharge_pct=Decimal("50.00"),
            max_complexity_surcharge_pct=Decimal("100.00"),
            max_discount_pct=Decimal("30.00"),
            enabled_pricing_models=[m.value for m in PricingModel],
            default_quote_validity_hours=72,
            is_active=True,
        )
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return policy


def ensure_default_service_categories(db: Session) -> None:
    existing = db.scalars(select(ServiceCategory.slug)).all()
    if existing:
        return
    for item in DEFAULT_SERVICE_CATEGORIES:
        db.add(ServiceCategory(**item, is_active=True))
    db.commit()


def validate_surcharge_map(
    surcharges: dict[str, Decimal] | None, *, max_pct: Decimal, field_name: str
) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for key, val in (surcharges or {}).items():
        pct = to_money(val)
        if pct < 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field_name} for '{key}' cannot be negative.",
            )
        if pct > max_pct:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field_name} for '{key}' ({pct}%) exceeds platform limit ({max_pct}%).",
            )
        normalized[str(key).upper()] = str(pct)
    return normalized


def record_pricing_audit(
    db: Session,
    *,
    actor_user_id: uuid.UUID | None,
    entity_type: str,
    entity_id: str,
    action: str,
    previous_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    reason: str | None = None,
) -> None:
    db.add(
        PricingAuditLog(
            actor_user_id=actor_user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            previous_values=previous_values,
            new_values=new_values,
            reason=reason,
        )
    )


def record_quotation_status(
    db: Session,
    *,
    request_obj: QuotationRequest,
    quotation_id: uuid.UUID | None,
    actor_user_id: uuid.UUID | None,
    previous_status: str,
    new_status: str,
    reason: str | None = None,
) -> None:
    db.add(
        QuotationStatusHistory(
            quotation_request_id=request_obj.id,
            quotation_id=quotation_id,
            actor_user_id=actor_user_id,
            previous_status=previous_status,
            new_status=new_status,
            reason=reason,
        )
    )


def expire_stale_quotes(db: Session, request_obj: QuotationRequest) -> bool:
    """Mark overdue PENDING quotes EXPIRED; return True if any row changed."""
    now = datetime.now(UTC)
    changed = False
    for quote in request_obj.quotations:
        if quote.status == QuotationStatus.PENDING.value and ensure_utc(quote.valid_until) <= now:
            prev = quote.status
            quote.status = QuotationStatus.EXPIRED.value
            record_quotation_status(
                db,
                request_obj=request_obj,
                quotation_id=quote.id,
                actor_user_id=None,
                previous_status=prev,
                new_status=QuotationStatus.EXPIRED.value,
                reason="Quotation validity expired.",
            )
            changed = True

    if changed and request_obj.status == QuotationRequestStatus.QUOTED.value:
        has_pending = any(q.status == QuotationStatus.PENDING.value for q in request_obj.quotations)
        if not has_pending:
            prev_req = request_obj.status
            request_obj.status = QuotationRequestStatus.EXPIRED.value
            record_quotation_status(
                db,
                request_obj=request_obj,
                quotation_id=None,
                actor_user_id=None,
                previous_status=prev_req,
                new_status=QuotationRequestStatus.EXPIRED.value,
                reason="All pending quotations expired.",
            )
    return changed


def serialize_vendor_pricing(item: VendorServicePricing) -> VendorServicePricingResponse:
    cat = item.service_category
    return VendorServicePricingResponse(
        id=item.id,
        vendor_profile_id=item.vendor_profile_id,
        service_category_id=item.service_category_id,
        service_name=cat.name if cat else None,
        service_slug=cat.slug if cat else None,
        pricing_unit=cat.pricing_unit if cat else None,
        subject=item.subject,
        work_mode=item.work_mode,
        pricing_model=item.pricing_model,
        currency=item.currency,
        base_price=item.base_price,
        rate_per_unit=item.rate_per_unit,
        minimum_order_amount=item.minimum_order_amount,
        complexity_surcharges=item.complexity_surcharges or {},
        urgency_surcharges=item.urgency_surcharges or {},
        custom_pricing_notes=item.custom_pricing_notes,
        is_active=item.is_active,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def serialize_quotation_request(
    db: Session, request_obj: QuotationRequest
) -> QuotationRequestResponse:
    vendor = db.get(VendorProfile, request_obj.vendor_profile_id)
    cat = request_obj.service_category
    return QuotationRequestResponse(
        id=request_obj.id,
        client_user_id=request_obj.client_user_id,
        vendor_profile_id=request_obj.vendor_profile_id,
        vendor_display_name=vendor.display_name if vendor else None,
        service_category_id=request_obj.service_category_id,
        service_name=cat.name if cat else None,
        title=request_obj.title,
        subject=request_obj.subject,
        work_mode=request_obj.work_mode,
        page_count=request_obj.page_count,
        word_count=request_obj.word_count,
        estimated_hours=request_obj.estimated_hours,
        complexity_level=request_obj.complexity_level,
        deadline_at=request_obj.deadline_at,
        additional_instructions=request_obj.additional_instructions,
        writing_language=request_obj.writing_language,
        service_address=request_obj.service_address,
        service_area_id=request_obj.service_area_id,
        service_city=request_obj.service_city,
        service_state=request_obj.service_state,
        service_pin_code=request_obj.service_pin_code,
        service_landmark=request_obj.service_landmark,
        service_latitude=request_obj.service_latitude,
        service_longitude=request_obj.service_longitude,
        estimated_snapshot=request_obj.estimated_snapshot,
        status=request_obj.status,
        accepted_quote_id=request_obj.accepted_quote_id,
        quotations=[
            QuotationResponse.model_validate(q, from_attributes=True)
            for q in request_obj.quotations
        ],
        status_history=[
            QuotationStatusHistoryResponse.model_validate(h, from_attributes=True)
            for h in request_obj.status_history
        ],
        created_at=request_obj.created_at,
        updated_at=request_obj.updated_at,
    )
