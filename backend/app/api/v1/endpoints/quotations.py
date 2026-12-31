"""Client & Vendor quotation request, response, revision, acceptance, and expiry endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_client_ip, require_roles, verify_csrf_token
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.auth import RoleName
from app.models.notification import NotificationType
from app.models.pricing import (
    PolicyScope,
    Quotation,
    QuotationRequest,
    QuotationRequestStatus,
    QuotationStatus,
    ServiceCategory,
    VendorServicePricing,
    WorkMode,
)
from app.models.profile import VendorProfile, VendorProfileStatus
from app.schemas.pricing import (
    QuotationActionRequest,
    QuotationRequestCreate,
    QuotationRequestResponse,
    VendorQuoteCreate,
)
from app.services.capacity import evaluate_writer_capacity, lock_vendor_for_capacity
from app.services.language_matching import (
    ensure_vendor_language_eligibility,
    normalize_writing_language,
)
from app.services.location import validate_service_location
from app.services.notifications import create_notification, send_notification_email_safe
from app.services.orders import create_order_from_accepted_quotation
from app.services.pricing import (
    expire_stale_quotes,
    get_or_create_policy,
    record_quotation_status,
    serialize_quotation_request,
)
from app.services.pricing_engine import (
    calculate_price_breakdown,
    ensure_utc,
    estimate_from_vendor_pricing,
)
from app.services.profiles import ensure_vendor_not_suspended, get_vendor_profile_or_404

router = APIRouter(tags=["Quotations"])

ClientAuth = Annotated[AuthContext, Depends(require_roles(RoleName.CLIENT.value))]
VendorAuth = Annotated[AuthContext, Depends(require_roles(RoleName.VENDOR.value))]


def _load_request(
    db: Session, request_id: uuid.UUID, *, lock: bool = False
) -> QuotationRequest | None:
    stmt = (
        select(QuotationRequest)
        .options(
            selectinload(QuotationRequest.service_category),
            selectinload(QuotationRequest.quotations),
            selectinload(QuotationRequest.status_history),
        )
        .where(QuotationRequest.id == request_id)
    )
    if lock:
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


# ---------------------------------------------------------------------------
# Client Quotation Routes
# ---------------------------------------------------------------------------
@router.post(
    "/client/quotations",
    response_model=QuotationRequestResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Submit a quotation request to a discoverable writer",
)
def create_quotation_request(
    payload: QuotationRequestCreate,
    request: Request,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> QuotationRequestResponse:
    rate_limiter.check(
        f"quotation_create:user:{ctx.user.id}",
        limit=settings.rate_limit_quotation_create_max,
        window_seconds=settings.rate_limit_quotation_create_window_seconds,
    )
    rate_limiter.check(
        f"quotation_create:ip:{get_client_ip(request)}",
        limit=settings.rate_limit_quotation_create_max,
        window_seconds=settings.rate_limit_quotation_create_window_seconds,
    )

    # Idempotency guard prevents duplicate submissions
    if payload.idempotency_key:
        existing = db.scalar(
            select(QuotationRequest)
            .options(
                selectinload(QuotationRequest.service_category),
                selectinload(QuotationRequest.quotations),
                selectinload(QuotationRequest.status_history),
            )
            .where(
                QuotationRequest.idempotency_key == payload.idempotency_key,
                QuotationRequest.client_user_id == ctx.user.id,
            )
        )
        if existing is not None:
            return serialize_quotation_request(db, existing)

    if ensure_utc(payload.deadline_at) <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Deadline must be in the future.",
        )

    # Authoritative Indore-only service-location validation (never trusts client GPS/area IDs).
    eligible, matched_area, loc_message, _ = validate_service_location(
        db,
        city=payload.service_city,
        state=payload.service_state,
        pin_code=payload.service_pin_code,
    )
    if not eligible or matched_area is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=loc_message,
        )

    vendor = db.scalar(
        select(VendorProfile).where(
            VendorProfile.id == payload.vendor_id,
            VendorProfile.is_publicly_visible.is_(True),
            VendorProfile.status != VendorProfileStatus.SUSPENDED.value,
        )
    )
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Writer not available.")

    category = db.get(ServiceCategory, payload.service_category_id)
    if category is None or not category.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Service category not found."
        )

    pricing = db.scalar(
        select(VendorServicePricing).where(
            VendorServicePricing.vendor_profile_id == vendor.id,
            VendorServicePricing.service_category_id == category.id,
            VendorServicePricing.is_active.is_(True),
            or_(
                VendorServicePricing.work_mode == payload.work_mode,
                VendorServicePricing.work_mode == WorkMode.BOTH.value,
            ),
        )
    )

    policy = get_or_create_policy(db, PolicyScope.WRITER_QUOTATION.value)
    estimate_snap = None
    if pricing is not None:
        try:
            est = estimate_from_vendor_pricing(
                policy=policy,
                vendor_pricing=pricing,
                page_count=payload.page_count,
                word_count=payload.word_count,
                estimated_hours=payload.estimated_hours,
                complexity_level=payload.complexity_level,
                deadline_at=payload.deadline_at,
            )
            estimate_snap = est.to_snapshot(policy_scope=policy.policy_scope)
        except HTTPException:
            estimate_snap = None

    ensure_vendor_language_eligibility(
        db,
        vendor_profile_id=vendor.id,
        writing_language=payload.writing_language,
    )
    req_obj = QuotationRequest(
        client_user_id=ctx.user.id,
        vendor_profile_id=vendor.id,
        vendor_service_pricing_id=pricing.id if pricing else None,
        service_category_id=category.id,
        title=payload.title.strip(),
        subject=payload.subject.strip() if payload.subject else None,
        work_mode=payload.work_mode,
        page_count=payload.page_count,
        word_count=payload.word_count,
        estimated_hours=payload.estimated_hours,
        complexity_level=payload.complexity_level,
        deadline_at=payload.deadline_at,
        additional_instructions=payload.additional_instructions,
        writing_language=normalize_writing_language(payload.writing_language),
        service_address=payload.service_address.strip(),
        service_area_id=matched_area.id,
        service_city=payload.service_city.strip(),
        service_state=payload.service_state.strip(),
        service_pin_code=payload.service_pin_code.strip(),
        service_landmark=payload.service_landmark.strip() if payload.service_landmark else None,
        service_latitude=payload.service_latitude,
        service_longitude=payload.service_longitude,
        estimated_snapshot=estimate_snap,
        status=QuotationRequestStatus.REQUESTED.value,
        idempotency_key=payload.idempotency_key,
    )
    db.add(req_obj)
    db.flush()
    record_quotation_status(
        db,
        request_obj=req_obj,
        quotation_id=None,
        actor_user_id=ctx.user.id,
        previous_status="NONE",
        new_status=QuotationRequestStatus.REQUESTED.value,
        reason="Client submitted quotation request.",
    )
    create_notification(
        db,
        user_id=vendor.user_id,
        notification_type=NotificationType.QUOTATION_REQUESTED,
        title="New quotation request",
        body=f"You received a new quotation request: {req_obj.title}.",
        link_url="/vendor/quotations",
        dedupe_key=f"quote_req:{req_obj.id}:requested",
    )
    db.commit()
    loaded = _load_request(db, req_obj.id)
    assert loaded is not None
    return serialize_quotation_request(db, loaded)


@router.get("/client/quotations", response_model=list[QuotationRequestResponse])
def list_client_quotations(
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[QuotationRequestResponse]:
    rows = db.scalars(
        select(QuotationRequest)
        .options(
            selectinload(QuotationRequest.service_category),
            selectinload(QuotationRequest.quotations),
            selectinload(QuotationRequest.status_history),
        )
        .where(QuotationRequest.client_user_id == ctx.user.id)
        .order_by(QuotationRequest.created_at.desc())
    ).all()
    changed = False
    for row in rows:
        if expire_stale_quotes(db, row):
            changed = True
    if changed:
        db.commit()
    return [serialize_quotation_request(db, r) for r in rows]


@router.get("/client/quotations/{request_id}", response_model=QuotationRequestResponse)
def get_client_quotation_detail(
    request_id: uuid.UUID,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> QuotationRequestResponse:
    req_obj = _load_request(db, request_id)
    if req_obj is None or req_obj.client_user_id != ctx.user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found."
        )
    if expire_stale_quotes(db, req_obj):
        db.commit()
    return serialize_quotation_request(db, req_obj)


@router.post(
    "/client/quotations/{request_id}/quotes/{quote_id}/accept",
    response_model=QuotationRequestResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Accept a valid, non-expired quotation (row-locked)",
)
def accept_quote(
    request_id: uuid.UUID,
    quote_id: uuid.UUID,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> QuotationRequestResponse:
    req_obj = _load_request(db, request_id, lock=True)
    if req_obj is None or req_obj.client_user_id != ctx.user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found."
        )
    if expire_stale_quotes(db, req_obj):
        db.commit()

    if req_obj.status in {
        QuotationRequestStatus.ACCEPTED.value,
        QuotationRequestStatus.CANCELLED.value,
        QuotationRequestStatus.REJECTED.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot accept a quotation when request status is {req_obj.status}.",
        )

    quote = next((q for q in req_obj.quotations if q.id == quote_id), None)
    if quote is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
    if quote.status != QuotationStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Quotation cannot be accepted in status {quote.status}.",
        )
    if ensure_utc(quote.valid_until) <= datetime.now(UTC):
        quote.status = QuotationStatus.EXPIRED.value
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Quotation has expired."
        )

    # Revalidate saved service location against currently active service areas BEFORE mutation.
    if (
        not req_obj.service_address
        or not req_obj.service_city
        or not req_obj.service_state
        or not req_obj.service_pin_code
    ):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Quotation request is missing a valid service location snapshot.",
        )
    loc_ok, matched_area, loc_msg, _ = validate_service_location(
        db,
        city=req_obj.service_city,
        state=req_obj.service_state,
        pin_code=req_obj.service_pin_code,
        order=None,
    )
    if not loc_ok or matched_area is None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Service location is no longer eligible for new orders: {loc_msg}",
        )

    # Validate writer capacity under row lock BEFORE mutating quotation or request state.
    lock_vendor_for_capacity(db, req_obj.vendor_profile_id)
    capacity = evaluate_writer_capacity(
        db,
        req_obj.vendor_profile_id,
        proposed_deadline_at=req_obj.deadline_at,
        proposed_complexity=req_obj.complexity_level,
    )
    if not capacity.can_accept_order:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{capacity.rejection_reason_code}: {capacity.rejection_reason} "
                f"(active={capacity.active_order_count}/{capacity.max_capacity})"
            ),
        )

    now = datetime.now(UTC)
    prev_req_status = req_obj.status
    try:
        quote.status = QuotationStatus.ACCEPTED.value
        quote.accepted_at = now
        req_obj.status = QuotationRequestStatus.ACCEPTED.value
        req_obj.accepted_quote_id = quote.id

        record_quotation_status(
            db,
            request_obj=req_obj,
            quotation_id=quote.id,
            actor_user_id=ctx.user.id,
            previous_status=prev_req_status,
            new_status=QuotationRequestStatus.ACCEPTED.value,
            reason="Client accepted quotation.",
        )
        # Phase 13: Re-validate writer language eligibility inside the acceptance transaction.
        ensure_vendor_language_eligibility(
            db,
            vendor_profile_id=req_obj.vendor_profile_id,
            writing_language=req_obj.writing_language,
        )
        # Phase 6: Automatically create exactly one Order atomically with quote acceptance.
        created_order = create_order_from_accepted_quotation(
            db,
            quote=quote,
            req_obj=req_obj,
            actor_user_id=ctx.user.id,
        )
        vendor_uid = db.scalar(
            select(VendorProfile.user_id).where(VendorProfile.id == req_obj.vendor_profile_id)
        )
        if vendor_uid is not None:
            create_notification(
                db,
                user_id=vendor_uid,
                notification_type=NotificationType.QUOTATION_ACCEPTED,
                title=f"Quotation accepted — {created_order.order_number}",
                body="A client accepted your quotation and created an order.",
                link_url=f"/vendor/orders/{created_order.id}",
                dedupe_key=f"quote:{quote.id}:accepted:vendor",
            )
        create_notification(
            db,
            user_id=req_obj.client_user_id,
            notification_type=NotificationType.ORDER_CONFIRMED,
            title=f"Order {created_order.order_number} created",
            body="Your quotation was accepted and your order is ready for payment.",
            link_url=f"/client/orders/{created_order.id}",
            dedupe_key=f"order:{created_order.id}:confirmed:client",
        )
        db.commit()
        if vendor_uid is not None:
            send_notification_email_safe(
                db,
                user_id=vendor_uid,
                subject=f"Quotation accepted — Order {created_order.order_number}",
                body="A client accepted your quotation and a new order has been created.",
                link_url=f"/vendor/orders/{created_order.id}",
            )
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
    loaded = _load_request(db, req_obj.id)
    assert loaded is not None
    return serialize_quotation_request(db, loaded)


@router.post(
    "/client/quotations/{request_id}/quotes/{quote_id}/reject",
    response_model=QuotationRequestResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def reject_quote(
    request_id: uuid.UUID,
    quote_id: uuid.UUID,
    payload: QuotationActionRequest,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> QuotationRequestResponse:
    req_obj = _load_request(db, request_id, lock=True)
    if req_obj is None or req_obj.client_user_id != ctx.user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found."
        )
    quote = next((q for q in req_obj.quotations if q.id == quote_id), None)
    if quote is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
    if quote.status != QuotationStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject quotation in status {quote.status}.",
        )

    prev_req_status = req_obj.status
    quote.status = QuotationStatus.REJECTED.value
    quote.rejected_at = datetime.now(UTC)
    req_obj.status = QuotationRequestStatus.REJECTED.value
    record_quotation_status(
        db,
        request_obj=req_obj,
        quotation_id=quote.id,
        actor_user_id=ctx.user.id,
        previous_status=prev_req_status,
        new_status=QuotationRequestStatus.REJECTED.value,
        reason=payload.reason,
    )
    vendor_uid = db.scalar(
        select(VendorProfile.user_id).where(VendorProfile.id == req_obj.vendor_profile_id)
    )
    if vendor_uid is not None:
        create_notification(
            db,
            user_id=vendor_uid,
            notification_type=NotificationType.QUOTATION_REJECTED,
            title="Quotation rejected",
            body=f"The client rejected your quotation for {req_obj.title}.",
            link_url="/vendor/quotations",
            dedupe_key=f"quote:{quote.id}:rejected:vendor",
        )
    db.commit()
    loaded = _load_request(db, req_obj.id)
    assert loaded is not None
    return serialize_quotation_request(db, loaded)


@router.post(
    "/client/quotations/{request_id}/cancel",
    response_model=QuotationRequestResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def cancel_quotation_request(
    request_id: uuid.UUID,
    payload: QuotationActionRequest,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> QuotationRequestResponse:
    req_obj = _load_request(db, request_id, lock=True)
    if req_obj is None or req_obj.client_user_id != ctx.user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found."
        )
    if req_obj.status == QuotationRequestStatus.ACCEPTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Accepted quotation requests cannot be cancelled here.",
        )

    prev_status = req_obj.status
    req_obj.status = QuotationRequestStatus.CANCELLED.value
    for q in req_obj.quotations:
        if q.status == QuotationStatus.PENDING.value:
            q.status = QuotationStatus.WITHDRAWN.value
    record_quotation_status(
        db,
        request_obj=req_obj,
        quotation_id=None,
        actor_user_id=ctx.user.id,
        previous_status=prev_status,
        new_status=QuotationRequestStatus.CANCELLED.value,
        reason=payload.reason,
    )
    db.commit()
    loaded = _load_request(db, req_obj.id)
    assert loaded is not None
    return serialize_quotation_request(db, loaded)


# ---------------------------------------------------------------------------
# Vendor Quotation Routes
# ---------------------------------------------------------------------------
@router.get("/vendor/quotations", response_model=list[QuotationRequestResponse])
def list_vendor_quotations(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[QuotationRequestResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    rows = db.scalars(
        select(QuotationRequest)
        .options(
            selectinload(QuotationRequest.service_category),
            selectinload(QuotationRequest.quotations),
            selectinload(QuotationRequest.status_history),
        )
        .where(QuotationRequest.vendor_profile_id == profile.id)
        .order_by(QuotationRequest.created_at.desc())
    ).all()
    changed = False
    for row in rows:
        if expire_stale_quotes(db, row):
            changed = True
    if changed:
        db.commit()
    return [serialize_quotation_request(db, r) for r in rows]


@router.get("/vendor/quotations/{request_id}", response_model=QuotationRequestResponse)
def get_vendor_quotation_detail(
    request_id: uuid.UUID,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> QuotationRequestResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    req_obj = _load_request(db, request_id)
    if req_obj is None or req_obj.vendor_profile_id != profile.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found."
        )
    if expire_stale_quotes(db, req_obj):
        db.commit()
    return serialize_quotation_request(db, req_obj)


@router.post(
    "/vendor/quotations/{request_id}/quote",
    response_model=QuotationRequestResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Issue or revise a quotation with server-side Decimal snapshot",
)
def submit_vendor_quote(
    request_id: uuid.UUID,
    payload: VendorQuoteCreate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> QuotationRequestResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    req_obj = _load_request(db, request_id, lock=True)
    if req_obj is None or req_obj.vendor_profile_id != profile.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found."
        )
    if req_obj.status in {
        QuotationRequestStatus.ACCEPTED.value,
        QuotationRequestStatus.CANCELLED.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit a quote when request status is {req_obj.status}.",
        )

    policy = get_or_create_policy(db, PolicyScope.WRITER_QUOTATION.value)
    breakdown = calculate_price_breakdown(
        policy=policy,
        pricing_model=payload.pricing_model,
        base_price=payload.base_price,
        rate_per_unit=payload.rate_per_unit,
        page_count=payload.page_count if payload.page_count is not None else req_obj.page_count,
        word_count=payload.word_count if payload.word_count is not None else req_obj.word_count,
        estimated_hours=(
            payload.estimated_hours
            if payload.estimated_hours is not None
            else req_obj.estimated_hours
        ),
        complexity_level=req_obj.complexity_level,
        deadline_at=req_obj.deadline_at,
        additional_charge=payload.additional_charge,
        discount_amount=payload.discount_amount,
        override_complexity_pct=payload.complexity_surcharge_pct,
        override_urgency_pct=payload.urgency_surcharge_pct,
        enforce_policy_bounds=True,
    )

    # Mark any prior PENDING quote as SUPERSEDED
    for existing in req_obj.quotations:
        if existing.status == QuotationStatus.PENDING.value:
            existing.status = QuotationStatus.SUPERSEDED.value

    max_ver = int(
        db.scalar(
            select(func.coalesce(func.max(Quotation.version_number), 0)).where(
                Quotation.quotation_request_id == req_obj.id
            )
        )
        or 0
    )
    now = datetime.now(UTC)
    quote = Quotation(
        quotation_request_id=req_obj.id,
        vendor_profile_id=profile.id,
        version_number=max_ver + 1,
        pricing_model=breakdown.pricing_model,
        currency=breakdown.currency,
        base_amount=breakdown.base_amount,
        quantity_amount=breakdown.quantity_amount,
        complexity_charge=breakdown.complexity_charge,
        urgency_charge=breakdown.urgency_charge,
        additional_charge=breakdown.additional_charge,
        discount_amount=breakdown.discount_amount,
        subtotal_amount=breakdown.subtotal_amount,
        platform_commission_rate_pct=breakdown.platform_commission_rate_pct,
        platform_commission_amount=breakdown.platform_commission_amount,
        writer_expected_earnings=breakdown.writer_expected_earnings,
        client_total_payable=breakdown.client_total_payable,
        breakdown_notes=payload.breakdown_notes,
        pricing_snapshot=breakdown.to_snapshot(
            policy_scope=policy.policy_scope,
            extras={"version_number": max_ver + 1},
        ),
        valid_until=now + timedelta(hours=payload.valid_hours),
        status=QuotationStatus.PENDING.value,
    )
    db.add(quote)
    db.flush()

    prev_status = req_obj.status
    req_obj.status = QuotationRequestStatus.QUOTED.value
    record_quotation_status(
        db,
        request_obj=req_obj,
        quotation_id=quote.id,
        actor_user_id=ctx.user.id,
        previous_status=prev_status,
        new_status=QuotationRequestStatus.QUOTED.value,
        reason=f"Vendor issued quote v{quote.version_number}.",
    )
    create_notification(
        db,
        user_id=req_obj.client_user_id,
        notification_type=NotificationType.QUOTATION_SENT,
        title="New quotation received",
        body=f"A writer issued quote v{quote.version_number} for {req_obj.title}.",
        link_url=f"/client/quotations/{req_obj.id}",
        dedupe_key=f"quote:{quote.id}:sent:client",
    )
    db.commit()
    send_notification_email_safe(
        db,
        user_id=req_obj.client_user_id,
        subject=f"New quotation received for {req_obj.title}",
        body=f"A writer sent quote v{quote.version_number} for your request.",
        link_url=f"/client/quotations/{req_obj.id}",
    )
    loaded = _load_request(db, req_obj.id)
    assert loaded is not None
    return serialize_quotation_request(db, loaded)


@router.post(
    "/vendor/quotations/{request_id}/reject",
    response_model=QuotationRequestResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_reject_request(
    request_id: uuid.UUID,
    payload: QuotationActionRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> QuotationRequestResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    req_obj = _load_request(db, request_id, lock=True)
    if req_obj is None or req_obj.vendor_profile_id != profile.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found."
        )
    if req_obj.status in {
        QuotationRequestStatus.ACCEPTED.value,
        QuotationRequestStatus.CANCELLED.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject request in status {req_obj.status}.",
        )

    prev_status = req_obj.status
    req_obj.status = QuotationRequestStatus.REJECTED.value
    for q in req_obj.quotations:
        if q.status == QuotationStatus.PENDING.value:
            q.status = QuotationStatus.WITHDRAWN.value
    record_quotation_status(
        db,
        request_obj=req_obj,
        quotation_id=None,
        actor_user_id=ctx.user.id,
        previous_status=prev_status,
        new_status=QuotationRequestStatus.REJECTED.value,
        reason=payload.reason,
    )
    create_notification(
        db,
        user_id=req_obj.client_user_id,
        notification_type=NotificationType.QUOTATION_REJECTED,
        title="Quotation request declined",
        body=f"The writer declined your quotation request for {req_obj.title}.",
        link_url=f"/client/quotations/{req_obj.id}",
        dedupe_key=f"quote_req:{req_obj.id}:rejected:client",
    )
    db.commit()
    loaded = _load_request(db, req_obj.id)
    assert loaded is not None
    return serialize_quotation_request(db, loaded)
