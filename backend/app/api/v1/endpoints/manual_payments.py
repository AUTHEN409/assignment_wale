"""Phase 8 (Revised) Manual Payment Management API endpoints (Client & Admin).

NO online gateways, NO Razorpay, NO automatic approval.
Only an authenticated ADMIN can transition a payment to SUCCEEDED.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_current_auth_context, require_roles, verify_csrf_token
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.manual_payment import (
    ManualPayment,
    ManualPaymentMethod,
    ManualPaymentStatus,
    PaymentStatusHistory,
)
from app.models.notification import NotificationType
from app.models.order import Order, OrderStatus
from app.models.profile import VendorProfile
from app.schemas.manual_payment import (
    AdminApprovePaymentRequest,
    AdminPaymentSettingsResponse,
    AdminPaymentSettingsUpdateRequest,
    AdminRejectPaymentRequest,
    ManualPaymentListResponse,
    ManualPaymentResponse,
    PublicPaymentInstructionsResponse,
)
from app.services.accounting import post_payment_verified_entry
from app.services.malware_scanner import scan_upload_or_reject
from app.services.manual_payments import (
    get_configured_payment_methods,
    get_or_create_payment_settings,
    is_payment_settings_configured,
    lock_order,
    lock_payment,
    transition_manual_payment,
    validate_payment_settings_completeness,
)
from app.services.notifications import (
    create_notification,
    notify_admins,
    send_notification_email_safe,
)
from app.services.storage import (
    get_storage_backend,
    read_validated_order_attachment,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["manual-payments"])

ClientAuth = Annotated[AuthContext, Depends(require_roles("CLIENT"))]
AdminAuth = Annotated[AuthContext, Depends(require_roles("ADMIN"))]
AnyAuth = Annotated[AuthContext, Depends(get_current_auth_context)]


def _serialize_payment(db: Session, p: ManualPayment) -> ManualPaymentResponse:
    order_number = db.scalar(select(Order.order_number).where(Order.id == p.order_id))
    return ManualPaymentResponse(
        id=p.id,
        order_id=p.order_id,
        client_user_id=p.client_user_id,
        order_number=order_number,
        payment_method=ManualPaymentMethod(p.payment_method),
        amount=p.amount,
        currency=p.currency,
        transaction_reference=p.transaction_reference,
        payment_date=p.payment_date,
        client_notes=p.client_notes,
        has_proof=bool(p.proof_storage_key),
        proof_filename=p.proof_filename,
        proof_mime_type=p.proof_mime_type,
        proof_size_bytes=p.proof_size_bytes,
        status=ManualPaymentStatus(p.status),
        reviewed_by_user_id=p.reviewed_by_user_id,
        reviewed_at=p.reviewed_at,
        rejection_reason=p.rejection_reason,
        submitted_at=p.submitted_at,
        created_at=p.created_at,
        updated_at=p.updated_at,
        status_history=p.status_history,
    )


def _load_payment(db: Session, payment_id: uuid.UUID) -> ManualPayment | None:
    return db.scalar(
        select(ManualPayment)
        .where(ManualPayment.id == payment_id)
        .options(selectinload(ManualPayment.status_history))
    )


def _to_public_instructions(settings_row) -> PublicPaymentInstructionsResponse:
    configured_methods = [
        ManualPaymentMethod(m)
        for m in get_configured_payment_methods(settings_row)
        if m in ManualPaymentMethod._value2member_map_
    ]
    configured = bool(settings_row.is_enabled and configured_methods)
    if not configured:
        return PublicPaymentInstructionsResponse(
            is_enabled=bool(settings_row.is_enabled),
            is_configured=False,
            accepted_methods=[],
            instructions=None,
        )
    has_upi = ManualPaymentMethod.UPI in configured_methods
    has_bank = ManualPaymentMethod.BANK_TRANSFER in configured_methods
    return PublicPaymentInstructionsResponse(
        is_enabled=True,
        is_configured=True,
        upi_id=settings_row.upi_id if has_upi else None,
        upi_display_name=settings_row.upi_display_name if has_upi else None,
        bank_account_holder=settings_row.bank_account_holder if has_bank else None,
        bank_name=settings_row.bank_name if has_bank else None,
        bank_account_number=settings_row.bank_account_number if has_bank else None,
        bank_ifsc=settings_row.bank_ifsc if has_bank else None,
        upi_qr_url=settings_row.upi_qr_url if has_upi else None,
        accepted_methods=configured_methods,
        instructions=settings_row.instructions,
    )


# ---------------------------------------------------------------------------
# CLIENT MANUAL PAYMENT ENDPOINTS
# ---------------------------------------------------------------------------


@router.get(
    "/client/payment-instructions",
    response_model=PublicPaymentInstructionsResponse,
    summary="Get admin-approved public manual payment instructions",
)
def get_public_payment_instructions(
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> PublicPaymentInstructionsResponse:
    _ = ctx
    row = get_or_create_payment_settings(db)
    db.commit()
    return _to_public_instructions(row)


@router.post(
    "/client/orders/{order_id}/payments",
    response_model=ManualPaymentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Submit manual payment details & optional receipt proof (NEVER auto-approved)",
)
async def submit_manual_payment(
    order_id: uuid.UUID,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    payment_method: Annotated[ManualPaymentMethod, Form()],
    transaction_reference: Annotated[str | None, Form()] = None,
    payment_date: Annotated[str | None, Form()] = None,
    client_notes: Annotated[str | None, Form()] = None,
    proof: Annotated[UploadFile | None, File()] = None,
) -> ManualPaymentResponse:
    rate_limiter.check(
        f"payment_submit:{ctx.user.id}",
        limit=settings.rate_limit_payment_submit_max,
        window_seconds=settings.rate_limit_payment_submit_window_seconds,
    )

    pay_settings = get_or_create_payment_settings(db)
    if not is_payment_settings_configured(pay_settings):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Manual payment instructions are not yet configured by the administrator.",
        )
    if payment_method.value not in get_configured_payment_methods(pay_settings):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payment method {payment_method.value} is not currently configured/accepted.",
        )

    order = lock_order(db, order_id)
    if order is None or order.client_user_id != ctx.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status in {OrderStatus.CANCELLED.value, OrderStatus.COMPLETED.value}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot submit payment for order in status {order.status}.",
        )
    if order.payment_status == ManualPaymentStatus.SUCCEEDED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order payment has already been verified.",
        )

    # Prevent duplicate simultaneous active submissions for the same order
    active_sub = db.scalar(
        select(ManualPayment.id).where(
            ManualPayment.order_id == order.id,
            ManualPayment.status.in_(
                [
                    ManualPaymentStatus.SUBMITTED.value,
                    ManualPaymentStatus.UNDER_REVIEW.value,
                ]
            ),
        )
    )
    if active_sub is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "A payment submission is already pending admin verification for this order."
            ),
        )

    cleaned_ref = transaction_reference.strip() if transaction_reference else None
    if payment_method in {ManualPaymentMethod.UPI, ManualPaymentMethod.BANK_TRANSFER}:
        if not cleaned_ref or len(cleaned_ref) < 6:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "Transaction reference (min 6 characters) is required for UPI/bank transfer."
                ),
            )

    parsed_date: datetime | None = None
    if payment_date and payment_date.strip():
        try:
            dt = datetime.fromisoformat(payment_date.strip().replace("Z", "+00:00"))
            parsed_date = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid payment_date format (expected ISO-8601).",
            ) from exc

    proof_key: str | None = None
    proof_name: str | None = None
    proof_mime: str | None = None
    proof_size: int | None = None
    proof_sha: str | None = None
    storage = get_storage_backend(settings)

    if proof is not None and proof.filename:
        data, safe_name, ext, norm_mime, checksum = await read_validated_order_attachment(
            upload=proof, settings=settings
        )
        if len(data) > settings.max_payment_proof_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Payment proof exceeds maximum allowed size.",
            )
        scan_upload_or_reject(data, settings=settings, category="payment_proof")
        proof_key = f"payment-proofs/{order.id}/{uuid.uuid4().hex}{ext}"
        storage.save(proof_key, data)
        proof_name = safe_name
        proof_mime = norm_mime
        proof_size = len(data)
        proof_sha = checksum

    now = datetime.now(UTC)
    payment = ManualPayment(
        order_id=order.id,
        client_user_id=ctx.user.id,
        payment_method=payment_method.value,
        # Strictly derive payable amount from immutable Order snapshot
        amount=Decimal(str(order.agreed_amount)),
        currency=order.currency,
        transaction_reference=cleaned_ref,
        payment_date=parsed_date,
        client_notes=client_notes.strip()[:1500] if client_notes else None,
        proof_storage_key=proof_key,
        proof_filename=proof_name,
        proof_mime_type=proof_mime,
        proof_size_bytes=proof_size,
        proof_sha256=proof_sha,
        status=ManualPaymentStatus.SUBMITTED.value,
        submitted_at=now,
        created_at=now,
        updated_at=now,
    )
    try:
        db.add(payment)
        db.flush()
        db.add(
            PaymentStatusHistory(
                payment_id=payment.id,
                order_id=order.id,
                actor_user_id=ctx.user.id,
                actor_role="CLIENT",
                previous_status=ManualPaymentStatus.PENDING.value,
                new_status=ManualPaymentStatus.SUBMITTED.value,
                reason=f"Client submitted manual {payment_method.value} payment details.",
                created_at=now,
            )
        )
        order.payment_status = ManualPaymentStatus.SUBMITTED.value
        order.updated_at = now
        notify_admins(
            db,
            notification_type=NotificationType.PAYMENT_SUBMITTED,
            title=f"Payment submitted for {order.order_number}",
            body="A client submitted manual payment details for verification.",
            link_url="/admin/payments",
            dedupe_prefix=f"payment:{payment.id}:submitted",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if proof_key:
            try:
                storage.delete(proof_key)
            except Exception as cleanup_exc:  # noqa: BLE001
                logger.warning("Orphan proof cleanup failed for %s: %s", proof_key, cleanup_exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A payment with this transaction reference already exists.",
        ) from exc
    except Exception:
        db.rollback()
        if proof_key:
            try:
                storage.delete(proof_key)
            except Exception as cleanup_exc:  # noqa: BLE001
                logger.warning("Orphan proof cleanup failed for %s: %s", proof_key, cleanup_exc)
        raise

    loaded = _load_payment(db, payment.id)
    assert loaded is not None
    return _serialize_payment(db, loaded)


@router.get("/client/orders/{order_id}/payments", response_model=list[ManualPaymentResponse])
def list_client_order_payments(
    order_id: uuid.UUID,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[ManualPaymentResponse]:
    order = db.get(Order, order_id)
    if order is None or order.client_user_id != ctx.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    rows = (
        db.scalars(
            select(ManualPayment)
            .where(ManualPayment.order_id == order.id)
            .options(selectinload(ManualPayment.status_history))
            .order_by(ManualPayment.created_at.desc())
        )
        .unique()
        .all()
    )
    return [_serialize_payment(db, p) for p in rows]


@router.get("/client/payments", response_model=ManualPaymentListResponse)
def list_client_payments(
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
    payment_status: Annotated[ManualPaymentStatus | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ManualPaymentListResponse:
    base = select(ManualPayment).where(ManualPayment.client_user_id == ctx.user.id)
    if payment_status is not None:
        base = base.where(ManualPayment.status == payment_status.value)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = (
        db.scalars(
            base.options(selectinload(ManualPayment.status_history))
            .order_by(ManualPayment.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return ManualPaymentListResponse(
        items=[_serialize_payment(db, p) for p in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/client/payments/{payment_id}", response_model=ManualPaymentResponse)
def get_client_payment(
    payment_id: uuid.UUID,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ManualPaymentResponse:
    payment = _load_payment(db, payment_id)
    if payment is None or payment.client_user_id != ctx.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
    return _serialize_payment(db, payment)


@router.get(
    "/payments/{payment_id}/proof",
    summary="Download private payment proof (owning CLIENT or ADMIN only — never vendors)",
)
def download_payment_proof(
    payment_id: uuid.UUID,
    ctx: AnyAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    payment = db.get(ManualPayment, payment_id)
    if payment is None or not payment.proof_storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proof not found.")
    is_admin = "ADMIN" in ctx.roles
    is_owner = payment.client_user_id == ctx.user.id
    if not (is_admin or is_owner):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proof not found.")

    storage = get_storage_backend(settings)
    raw = storage.read(payment.proof_storage_key)
    safe_name = (payment.proof_filename or "receipt").replace('"', "_")
    return Response(
        content=raw,
        media_type=payment.proof_mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


# ---------------------------------------------------------------------------
# ADMIN PAYMENT SETTINGS & VERIFICATION ENDPOINTS
# ---------------------------------------------------------------------------


@router.get("/admin/payment-settings", response_model=AdminPaymentSettingsResponse)
def admin_get_payment_settings(
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminPaymentSettingsResponse:
    _ = ctx
    row = get_or_create_payment_settings(db)
    db.commit()
    return AdminPaymentSettingsResponse(
        is_enabled=row.is_enabled,
        is_configured=is_payment_settings_configured(row),
        upi_id=row.upi_id,
        upi_display_name=row.upi_display_name,
        bank_account_holder=row.bank_account_holder,
        bank_name=row.bank_name,
        bank_account_number=row.bank_account_number,
        bank_ifsc=row.bank_ifsc,
        upi_qr_url=row.upi_qr_url,
        accepted_methods=[
            ManualPaymentMethod(m)
            for m in (row.accepted_methods or [])
            if m in ManualPaymentMethod._value2member_map_
        ],
        instructions=row.instructions,
        updated_at=row.updated_at,
    )


@router.put(
    "/admin/payment-settings",
    response_model=AdminPaymentSettingsResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_update_payment_settings(
    payload: AdminPaymentSettingsUpdateRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminPaymentSettingsResponse:
    errors = validate_payment_settings_completeness(
        is_enabled=payload.is_enabled,
        accepted_methods=[m.value for m in payload.accepted_methods],
        upi_id=payload.upi_id,
        upi_qr_url=payload.upi_qr_url,
        bank_account_holder=payload.bank_account_holder,
        bank_name=payload.bank_name,
        bank_account_number=payload.bank_account_number,
        bank_ifsc=payload.bank_ifsc,
        instructions=payload.instructions,
    )
    if errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=" ".join(errors),
        )
    row = get_or_create_payment_settings(db)
    row.is_enabled = payload.is_enabled
    row.upi_id = payload.upi_id.strip() if payload.upi_id else None
    row.upi_display_name = payload.upi_display_name.strip() if payload.upi_display_name else None
    row.bank_account_holder = (
        payload.bank_account_holder.strip() if payload.bank_account_holder else None
    )
    row.bank_name = payload.bank_name.strip() if payload.bank_name else None
    row.bank_account_number = (
        payload.bank_account_number.strip() if payload.bank_account_number else None
    )
    row.bank_ifsc = payload.bank_ifsc.strip().upper() if payload.bank_ifsc else None
    row.upi_qr_url = payload.upi_qr_url.strip() if payload.upi_qr_url else None
    row.accepted_methods = [m.value for m in payload.accepted_methods]
    row.instructions = payload.instructions.strip() if payload.instructions else None
    row.updated_by_user_id = ctx.user.id
    row.updated_at = datetime.now(UTC)
    db.commit()
    return admin_get_payment_settings(ctx=ctx, db=db)


@router.get("/admin/payments", response_model=ManualPaymentListResponse)
def admin_list_payments(
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
    payment_status: Annotated[ManualPaymentStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ManualPaymentListResponse:
    _ = ctx
    base = select(ManualPayment)
    if payment_status is not None:
        base = base.where(ManualPayment.status == payment_status.value)
    if search and search.strip():
        term = f"%{search.strip()}%"
        base = base.where(ManualPayment.transaction_reference.ilike(term))
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = (
        db.scalars(
            base.options(selectinload(ManualPayment.status_history))
            .order_by(ManualPayment.submitted_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return ManualPaymentListResponse(
        items=[_serialize_payment(db, p) for p in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/admin/payments/{payment_id}", response_model=ManualPaymentResponse)
def admin_get_payment(
    payment_id: uuid.UUID,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ManualPaymentResponse:
    _ = ctx
    p = _load_payment(db, payment_id)
    if p is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
    return _serialize_payment(db, p)


@router.post(
    "/admin/payments/{payment_id}/mark-under-review",
    response_model=ManualPaymentResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_mark_under_review(
    payment_id: uuid.UUID,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ManualPaymentResponse:
    payment = lock_payment(db, payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
    order = lock_order(db, payment.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    transition_manual_payment(
        db,
        payment=payment,
        order=order,
        new_status=ManualPaymentStatus.UNDER_REVIEW.value,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        reason="Admin started reviewing manual payment submission.",
    )
    db.commit()
    loaded = _load_payment(db, payment.id)
    assert loaded is not None
    return _serialize_payment(db, loaded)


@router.post(
    "/admin/payments/{payment_id}/approve",
    response_model=ManualPaymentResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_approve_payment(
    payment_id: uuid.UUID,
    payload: AdminApprovePaymentRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ManualPaymentResponse:
    payment = lock_payment(db, payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
    order = lock_order(db, payment.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    if payment.status == ManualPaymentStatus.SUCCEEDED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment has already been approved.",
        )
    if order.payment_status == ManualPaymentStatus.SUCCEEDED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order already has an approved payment.",
        )
    if Decimal(str(payment.amount)) != Decimal(str(order.agreed_amount)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment amount does not match immutable agreed order amount.",
        )

    transition_manual_payment(
        db,
        payment=payment,
        order=order,
        new_status=ManualPaymentStatus.SUCCEEDED.value,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        reason=payload.notes or "Admin verified receipt of funds and approved payment.",
    )
    # Phase 9: Atomically post balanced double-entry journal (DR Cash / CR Client Funds Held).
    post_payment_verified_entry(db, payment=payment, order=order, admin_user_id=ctx.user.id)
    create_notification(
        db,
        user_id=order.client_user_id,
        notification_type=NotificationType.PAYMENT_APPROVED,
        title=f"Payment approved for {order.order_number}",
        body="Your manual payment has been verified and approved.",
        link_url=f"/client/orders/{order.id}",
        dedupe_key=f"payment:{payment.id}:approved",
    )
    vendor_uid = db.scalar(
        select(VendorProfile.user_id).where(VendorProfile.id == order.vendor_profile_id)
    )
    if vendor_uid is not None:
        create_notification(
            db,
            user_id=vendor_uid,
            notification_type=NotificationType.PAYMENT_APPROVED,
            title=f"Order {order.order_number} funded",
            body="Client payment is verified. You can proceed with work.",
            link_url=f"/vendor/orders/{order.id}",
            dedupe_key=f"payment:{payment.id}:approved:vendor",
        )
    db.commit()
    send_notification_email_safe(
        db,
        user_id=order.client_user_id,
        subject=f"Payment approved for order {order.order_number}",
        body="Your manual payment has been verified by an administrator.",
        link_url=f"/client/orders/{order.id}",
    )
    loaded = _load_payment(db, payment.id)
    assert loaded is not None
    return _serialize_payment(db, loaded)


@router.post(
    "/admin/payments/{payment_id}/reject",
    response_model=ManualPaymentResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_reject_payment(
    payment_id: uuid.UUID,
    payload: AdminRejectPaymentRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ManualPaymentResponse:
    payment = lock_payment(db, payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")
    order = lock_order(db, payment.order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    transition_manual_payment(
        db,
        payment=payment,
        order=order,
        new_status=ManualPaymentStatus.REJECTED.value,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        reason=payload.reason.strip(),
    )
    create_notification(
        db,
        user_id=order.client_user_id,
        notification_type=NotificationType.PAYMENT_REJECTED,
        title=f"Payment rejected for {order.order_number}",
        body="Your submitted payment could not be verified. Please review and resubmit.",
        link_url="/client/payments",
        dedupe_key=f"payment:{payment.id}:rejected",
    )
    db.commit()
    send_notification_email_safe(
        db,
        user_id=order.client_user_id,
        subject=f"Payment update for order {order.order_number}",
        body="Your submitted payment was rejected. Please review the reason and resubmit.",
        link_url="/client/payments",
    )
    loaded = _load_payment(db, payment.id)
    assert loaded is not None
    return _serialize_payment(db, loaded)
