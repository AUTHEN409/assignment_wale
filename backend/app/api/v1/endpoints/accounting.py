"""Phase 9 Accounting, Vendor Payouts & Manual Refunds API endpoints.

Strict RBAC:
- VENDOR: reads ONLY own earnings, payout account & payout history; updates own payout account.
- CLIENT: requests/views manual refunds ONLY for own orders; cannot alter financial records.
- ADMIN: full finance dashboard summary, immutable ledger, manual payout recording,
  manual refund review/mark-paid, and financial audit trail.

NO Razorpay, NO Stripe, NO automated bank transfers.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, require_roles, verify_csrf_token
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.accounting import (
    AccountType,
    FinancialAuditEvent,
    JournalEntry,
    LedgerAccount,
    LedgerDirection,
    LedgerLine,
    ManualRefund,
    PayoutStatus,
    RefundStatus,
    VendorPayout,
    VendorPayoutAccount,
)
from app.models.manual_payment import ManualPayment, ManualPaymentStatus
from app.models.notification import NotificationType
from app.models.order import Order
from app.models.profile import VendorProfile
from app.schemas.accounting import (
    AdminFinanceSummaryResponse,
    FinancialAuditEventResponse,
    JournalEntryResponse,
    LedgerLineResponse,
    ManualRefundCreateRequest,
    ManualRefundMarkPaidRequest,
    ManualRefundResponse,
    RecoveryHistoryItem,
    RefundDestinationVerifyRequest,
    VendorPayoutAccountResponse,
    VendorPayoutAccountUpdateRequest,
    VendorPayoutCreateRequest,
    VendorPayoutResponse,
    WriterEarningsSummaryResponse,
    WriterReceivableSummaryItem,
)
from app.services.accounting import (
    CLIENT_FUNDS_HELD_CODE,
    PLATFORM_COMMISSION_REVENUE_CODE,
    ensure_platform_accounts,
    get_account_balance,
    get_or_create_account,
    get_recovery_history,
    get_writer_earnings_summary,
    mask_account_number,
    mask_ifsc_code,
    mask_upi_id,
    post_payout_paid_entry,
    post_refund_paid_entry,
    q2,
    record_financial_audit,
    writer_payable_code,
)
from app.services.notifications import create_notification, send_notification_email_safe

router = APIRouter(tags=["accounting"])

VendorAuth = Annotated[AuthContext, Depends(require_roles("VENDOR"))]
ClientAuth = Annotated[AuthContext, Depends(require_roles("CLIENT"))]
AdminAuth = Annotated[AuthContext, Depends(require_roles("ADMIN"))]
DbSession = Annotated[Session, Depends(get_db)]


class _RefundDecisionRequest(BaseModel):
    review_reason: str = Field(..., min_length=3, max_length=1000)


def _require_vendor_profile(db: Session, user_id: uuid.UUID) -> VendorProfile:
    vp = db.scalar(select(VendorProfile).where(VendorProfile.user_id == user_id))
    if vp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found.",
        )
    return vp


def _lock_vendor_profile(db: Session, vendor_profile_id: uuid.UUID) -> VendorProfile:
    stmt = select(VendorProfile).where(VendorProfile.id == vendor_profile_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    vp = db.scalar(stmt)
    if vp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found.",
        )
    return vp


def _lock_payment_for_refund(db: Session, payment_id: uuid.UUID) -> ManualPayment | None:
    """Lock the ManualPayment row (SELECT ... FOR UPDATE on PostgreSQL) to serialize refunds."""
    stmt = select(ManualPayment).where(ManualPayment.id == payment_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def _lock_refund(db: Session, refund_id: uuid.UUID) -> ManualRefund:
    stmt = select(ManualRefund).where(ManualRefund.id == refund_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    refund = db.scalar(stmt)
    if refund is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund request not found.",
        )
    return refund


def _serialize_refund(refund: ManualRefund) -> ManualRefundResponse:
    """Serialize refund with strictly masked destination details (never raw PII/bank data)."""
    return ManualRefundResponse(
        id=refund.id,
        order_id=refund.order_id,
        payment_id=refund.payment_id,
        amount=refund.amount,
        currency=refund.currency,
        payment_method=refund.payment_method,
        reason=refund.reason,
        status=refund.status,
        transaction_reference=refund.transaction_reference,
        destination_type=refund.destination_type,
        destination_upi_masked=mask_upi_id(refund.destination_upi_id),
        destination_account_holder=refund.destination_account_holder,
        destination_bank_name=refund.destination_bank_name,
        destination_account_number_masked=mask_account_number(refund.destination_account_number),
        destination_ifsc_masked=mask_ifsc_code(refund.destination_ifsc_code),
        destination_ownership_confirmed=refund.destination_ownership_confirmed,
        destination_verified=refund.destination_verified,
        destination_verified_by_user_id=refund.destination_verified_by_user_id,
        destination_verified_at=refund.destination_verified_at,
        destination_verification_note=refund.destination_verification_note,
        reviewed_by_user_id=refund.reviewed_by_user_id,
        review_reason=refund.review_reason,
        reviewed_at=refund.reviewed_at,
        paid_at=refund.paid_at,
        created_at=refund.created_at,
    )


def _serialize_payout(payout: VendorPayout, vendor_name: str | None = None) -> VendorPayoutResponse:
    return VendorPayoutResponse(
        id=payout.id,
        vendor_profile_id=payout.vendor_profile_id,
        vendor_display_name=vendor_name,
        order_id=payout.order_id,
        amount=payout.amount,
        currency=payout.currency,
        payment_method=payout.payment_method,
        transaction_reference=payout.transaction_reference,
        payment_date=payout.payment_date,
        status=payout.status,
        processed_by_user_id=payout.processed_by_user_id,
        notes=payout.notes,
        paid_at=payout.paid_at,
        created_at=payout.created_at,
    )


# ---------------------------------------------------------------------------
# Vendor Earnings & Payout Account (VENDOR only)
# ---------------------------------------------------------------------------


@router.get("/vendor/earnings", response_model=WriterEarningsSummaryResponse)
def get_vendor_earnings(
    ctx: VendorAuth,
    db: DbSession,
) -> WriterEarningsSummaryResponse:
    vp = _require_vendor_profile(db, ctx.user.id)
    summary = get_writer_earnings_summary(db, vp.id)
    acct = db.scalar(
        select(VendorPayoutAccount).where(VendorPayoutAccount.vendor_profile_id == vp.id)
    )
    payouts = list(
        db.scalars(
            select(VendorPayout)
            .where(VendorPayout.vendor_profile_id == vp.id)
            .order_by(VendorPayout.created_at.desc())
        )
    )
    db.commit()
    return WriterEarningsSummaryResponse(
        currency="INR",
        total_earnings=summary["total_earnings"],
        pending_earnings=summary["pending_earnings"],
        available_payout_balance=summary["available_payout_balance"],
        outstanding_recoverable_balance=summary["outstanding_recoverable_balance"],
        recovered_from_future_earnings=summary["recovered_from_future_earnings"],
        paid_earnings=summary["paid_earnings"],
        payout_account=VendorPayoutAccountResponse.model_validate(acct) if acct else None,
        payouts=[_serialize_payout(p, vp.display_name) for p in payouts],
        recovery_history=[
            RecoveryHistoryItem(**item) for item in summary["recovery_history"]
        ],
    )


@router.put(
    "/vendor/payout-account",
    response_model=VendorPayoutAccountResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def upsert_vendor_payout_account(
    payload: VendorPayoutAccountUpdateRequest,
    ctx: VendorAuth,
    db: DbSession,
) -> VendorPayoutAccountResponse:
    rate_limiter.check(f"payout_acct:{ctx.user.id}", limit=10, window_seconds=300)
    vp = _require_vendor_profile(db, ctx.user.id)

    upi_id = (payload.upi_id or "").strip() or None
    holder = (payload.account_holder_name or "").strip() or None
    bank = (payload.bank_name or "").strip() or None
    acct_no = (payload.account_number or "").strip() or None
    ifsc = (payload.ifsc_code or "").strip().upper() or None

    if payload.preferred_method == "UPI" and not upi_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="UPI ID is required when preferred_method is UPI.",
        )
    if payload.preferred_method == "BANK_TRANSFER" and not (holder and bank and acct_no and ifsc):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Account holder name, bank name, account number, and IFSC code "
                "are required for BANK_TRANSFER."
            ),
        )

    acct = db.scalar(
        select(VendorPayoutAccount).where(VendorPayoutAccount.vendor_profile_id == vp.id)
    )
    if acct is None:
        acct = VendorPayoutAccount(vendor_profile_id=vp.id)
        db.add(acct)
    acct.preferred_method = payload.preferred_method
    acct.upi_id = upi_id
    acct.account_holder_name = holder
    acct.bank_name = bank
    acct.account_number = acct_no
    acct.ifsc_code = ifsc
    db.flush()

    record_financial_audit(
        db,
        actor_user_id=ctx.user.id,
        actor_role="VENDOR",
        action="PAYOUT_ACCOUNT_UPDATED",
        detail=f"Updated payout account preferred method to {payload.preferred_method}.",
    )
    db.commit()
    db.refresh(acct)
    return VendorPayoutAccountResponse.model_validate(acct)


# ---------------------------------------------------------------------------
# Client Manual Refund Requests (CLIENT only, own orders)
# ---------------------------------------------------------------------------


@router.post(
    "/client/orders/{order_id}/refunds",
    response_model=ManualRefundResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def request_client_refund(
    order_id: uuid.UUID,
    payload: ManualRefundCreateRequest,
    ctx: ClientAuth,
    db: DbSession,
) -> ManualRefundResponse:
    rate_limiter.check(f"refund_req:{ctx.user.id}", limit=10, window_seconds=300)
    if payload.order_id != order_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Path order_id does not match payload order_id.",
        )

    order = db.get(Order, order_id)
    if order is None or order.client_user_id != ctx.user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    payment = _lock_payment_for_refund(db, payload.payment_id)
    if (
        payment is None
        or payment.order_id != order.id
        or payment.client_user_id != ctx.user.id
        or payment.status != ManualPaymentStatus.SUCCEEDED.value
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A verified (SUCCEEDED) payment for this order is required for a refund.",
        )

    prior_total = q2(
        db.scalar(
            select(func.coalesce(func.sum(ManualRefund.amount), 0)).where(
                ManualRefund.payment_id == payment.id,
                ManualRefund.status != RefundStatus.REJECTED.value,
            )
        )
        or 0
    )
    req_amt = q2(payload.amount)
    max_remaining = q2(q2(payment.amount) - prior_total)
    if req_amt > max_remaining:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"Refund amount {req_amt} exceeds remaining refundable balance {max_remaining}."
            ),
        )

    # Validate refund destination & explicit client ownership confirmation
    if not payload.destination_ownership_confirmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="You must explicitly confirm that the refund destination belongs to you.",
        )
    dest_upi = (payload.destination_upi_id or "").strip() or None
    dest_holder = (payload.destination_account_holder or "").strip() or None
    dest_bank = (payload.destination_bank_name or "").strip() or None
    dest_acct = (payload.destination_account_number or "").strip() or None
    dest_ifsc = (payload.destination_ifsc_code or "").strip().upper() or None
    if payload.destination_type == "UPI" and not dest_upi:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A UPI ID is required when destination_type is UPI.",
        )
    if payload.destination_type == "BANK_TRANSFER" and not (
        dest_holder and dest_bank and dest_acct and dest_ifsc
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Account holder, bank name, account number, and IFSC code "
                "are required for BANK_TRANSFER refund destinations."
            ),
        )

    refund = ManualRefund(
        order_id=order.id,
        payment_id=payment.id,
        amount=req_amt,
        currency=order.currency,
        payment_method=payload.payment_method,
        reason=payload.reason.strip(),
        status=RefundStatus.REQUESTED.value,
        destination_type=payload.destination_type,
        destination_upi_id=dest_upi if payload.destination_type == "UPI" else None,
        destination_account_holder=(
            dest_holder if payload.destination_type == "BANK_TRANSFER" else None
        ),
        destination_bank_name=(
            dest_bank if payload.destination_type == "BANK_TRANSFER" else None
        ),
        destination_account_number=(
            dest_acct if payload.destination_type == "BANK_TRANSFER" else None
        ),
        destination_ifsc_code=(
            dest_ifsc if payload.destination_type == "BANK_TRANSFER" else None
        ),
        destination_ownership_confirmed=True,
        destination_verified=False,
        requested_by_user_id=ctx.user.id,
    )
    db.add(refund)
    db.flush()

    record_financial_audit(
        db,
        actor_user_id=ctx.user.id,
        actor_role="CLIENT",
        action="REFUND_REQUESTED",
        order_id=order.id,
        refund_id=refund.id,
        detail=(
            f"Client requested refund of {req_amt} {order.currency} "
            f"(destination_type={payload.destination_type})."
        ),
    )
    db.commit()
    db.refresh(refund)
    return _serialize_refund(refund)


@router.get("/client/orders/{order_id}/refunds", response_model=list[ManualRefundResponse])
def list_client_order_refunds(
    order_id: uuid.UUID,
    ctx: ClientAuth,
    db: DbSession,
) -> list[ManualRefundResponse]:
    order = db.get(Order, order_id)
    if order is None or order.client_user_id != ctx.user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )
    rows = list(
        db.scalars(
            select(ManualRefund)
            .where(ManualRefund.order_id == order.id)
            .order_by(ManualRefund.created_at.desc())
        )
    )
    return [_serialize_refund(r) for r in rows]


# ---------------------------------------------------------------------------
# Admin Finance, Ledger, Payouts, Refunds & Audit (ADMIN only)
# ---------------------------------------------------------------------------


@router.get("/admin/finance/summary", response_model=AdminFinanceSummaryResponse)
def get_admin_finance_summary(
    _ctx: AdminAuth,
    db: DbSession,
) -> AdminFinanceSummaryResponse:
    accts = ensure_platform_accounts(db)
    total_verified = q2(
        db.scalar(
            select(func.coalesce(func.sum(ManualPayment.amount), 0)).where(
                ManualPayment.status == ManualPaymentStatus.SUCCEEDED.value
            )
        )
        or 0
    )
    commission_rev = get_account_balance(db, accts[PLATFORM_COMMISSION_REVENUE_CODE])
    client_funds = get_account_balance(db, accts[CLIENT_FUNDS_HELD_CODE])

    writer_accts = list(
        db.scalars(
            select(LedgerAccount).where(LedgerAccount.code.like("WRITER_PAYABLE:%"))
        )
    )
    writer_payable = q2(
        sum((get_account_balance(db, a) for a in writer_accts), Decimal("0.00"))
    )

    receivable_accts = list(
        db.scalars(
            select(LedgerAccount).where(LedgerAccount.code.like("WRITER_RECEIVABLE:%"))
        )
    )
    rec_vendor_ids = {a.vendor_profile_id for a in receivable_accts if a.vendor_profile_id}
    rec_names: dict[uuid.UUID, str] = {}
    if rec_vendor_ids:
        vps = db.scalars(select(VendorProfile).where(VendorProfile.id.in_(rec_vendor_ids)))
        rec_names = {v.id: v.display_name for v in vps}
    writer_receivables: list[WriterReceivableSummaryItem] = []
    writer_receivable_total = Decimal("0.00")
    for ra in receivable_accts:
        bal = max(Decimal("0.00"), get_account_balance(db, ra))
        if bal > Decimal("0.00") and ra.vendor_profile_id is not None:
            writer_receivable_total = q2(writer_receivable_total + bal)
            writer_receivables.append(
                WriterReceivableSummaryItem(
                    vendor_profile_id=ra.vendor_profile_id,
                    vendor_display_name=rec_names.get(ra.vendor_profile_id),
                    recoverable_balance=bal,
                    currency=ra.currency,
                )
            )

    total_payouts = q2(
        db.scalar(
            select(func.coalesce(func.sum(VendorPayout.amount), 0)).where(
                VendorPayout.status == PayoutStatus.PAID.value
            )
        )
        or 0
    )
    total_refunds = q2(
        db.scalar(
            select(func.coalesce(func.sum(ManualRefund.amount), 0)).where(
                ManualRefund.status == RefundStatus.PAID.value
            )
        )
        or 0
    )
    pending_refunds = int(
        db.scalar(
            select(func.count(ManualRefund.id)).where(
                ManualRefund.status.in_(
                    [RefundStatus.REQUESTED.value, RefundStatus.APPROVED.value]
                )
            )
        )
        or 0
    )

    total_dr = q2(
        db.scalar(
            select(func.coalesce(func.sum(LedgerLine.amount), 0)).where(
                LedgerLine.direction == LedgerDirection.DEBIT.value
            )
        )
        or 0
    )
    total_cr = q2(
        db.scalar(
            select(func.coalesce(func.sum(LedgerLine.amount), 0)).where(
                LedgerLine.direction == LedgerDirection.CREDIT.value
            )
        )
        or 0
    )
    db.commit()
    return AdminFinanceSummaryResponse(
        currency="INR",
        total_verified_revenue=total_verified,
        platform_commission_revenue=commission_rev,
        client_funds_held=client_funds,
        writer_payable_balance=writer_payable,
        writer_receivable_balance=writer_receivable_total,
        total_writer_payouts=total_payouts,
        total_refunds_paid=total_refunds,
        pending_refund_requests=pending_refunds,
        writer_receivables=writer_receivables,
        recovery_history=[RecoveryHistoryItem(**item) for item in get_recovery_history(db)],
        ledger_balanced=(total_dr == total_cr),
    )


@router.get("/admin/finance/ledger", response_model=list[JournalEntryResponse])
def list_admin_ledger(
    _ctx: AdminAuth,
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[JournalEntryResponse]:
    entries = list(
        db.scalars(
            select(JournalEntry)
            .options(selectinload(JournalEntry.lines).selectinload(LedgerLine.account))
            .order_by(JournalEntry.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    result: list[JournalEntryResponse] = []
    for e in entries:
        lines = [
            LedgerLineResponse(
                id=ln.id,
                account_id=ln.account_id,
                account_code=ln.account.code if ln.account else None,
                direction=ln.direction,
                amount=ln.amount,
                currency=ln.currency,
            )
            for ln in e.lines
        ]
        result.append(
            JournalEntryResponse(
                id=e.id,
                entry_type=e.entry_type,
                idempotency_key=e.idempotency_key,
                order_id=e.order_id,
                payment_id=e.payment_id,
                payout_id=e.payout_id,
                refund_id=e.refund_id,
                description=e.description,
                created_at=e.created_at,
                lines=lines,
            )
        )
    return result


class _AdminWriterBalanceItem(BaseModel):
    vendor_profile_id: uuid.UUID
    display_name: str
    currency: str = "INR"
    available_payable_balance: Decimal
    outstanding_recoverable_balance: Decimal


@router.get("/admin/finance/writer-balances", response_model=list[_AdminWriterBalanceItem])
def list_admin_writer_balances(
    _ctx: AdminAuth,
    db: DbSession,
    search: str | None = Query(default=None, max_length=120),
) -> list[_AdminWriterBalanceItem]:
    """Admin-only writer balance selector (no private payout account details exposed)."""
    stmt = select(VendorProfile).order_by(VendorProfile.display_name.asc())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(VendorProfile.display_name.ilike(pattern))
    profiles = list(db.scalars(stmt.limit(100)))
    items: list[_AdminWriterBalanceItem] = []
    for vp in profiles:
        summary = get_writer_earnings_summary(db, vp.id)
        items.append(
            _AdminWriterBalanceItem(
                vendor_profile_id=vp.id,
                display_name=vp.display_name,
                currency="INR",
                available_payable_balance=summary["available_payout_balance"],
                outstanding_recoverable_balance=summary["outstanding_recoverable_balance"],
            )
        )
    db.commit()
    return items


@router.get("/admin/finance/payouts", response_model=list[VendorPayoutResponse])
def list_admin_payouts(
    _ctx: AdminAuth,
    db: DbSession,
) -> list[VendorPayoutResponse]:
    rows = list(db.scalars(select(VendorPayout).order_by(VendorPayout.created_at.desc())))
    vendor_ids = {r.vendor_profile_id for r in rows}
    names: dict[uuid.UUID, str] = {}
    if vendor_ids:
        vps = db.scalars(select(VendorProfile).where(VendorProfile.id.in_(vendor_ids)))
        names = {v.id: v.display_name for v in vps}
    return [_serialize_payout(r, names.get(r.vendor_profile_id)) for r in rows]


@router.post(
    "/admin/finance/payouts",
    response_model=VendorPayoutResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def record_admin_payout(
    payload: VendorPayoutCreateRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> VendorPayoutResponse:
    rate_limiter.check(f"admin_payout:{ctx.user.id}", limit=20, window_seconds=60)
    tx_ref = payload.transaction_reference.strip()
    dup = db.scalar(
        select(VendorPayout.id).where(VendorPayout.transaction_reference == tx_ref)
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A payout with this transaction reference already exists.",
        )

    vp = _lock_vendor_profile(db, payload.vendor_profile_id)
    if payload.order_id is not None:
        order = db.get(Order, payload.order_id)
        if order is None or order.vendor_profile_id != vp.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found for this vendor.",
            )

    writer_acct = get_or_create_account(
        db,
        code=writer_payable_code(vp.id),
        name=f"Writer Payable ({vp.id})",
        account_type=AccountType.LIABILITY,
        vendor_profile_id=vp.id,
        currency=payload.currency.upper(),
        lock=True,
    )
    available = get_account_balance(db, writer_acct)
    req_amt = q2(payload.amount)
    if req_amt > available:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Payout amount {req_amt} exceeds available writer payable balance {available}."
            ),
        )

    now = datetime.now(UTC)
    payout = VendorPayout(
        vendor_profile_id=vp.id,
        order_id=payload.order_id,
        amount=req_amt,
        currency=payload.currency.upper(),
        payment_method=payload.payment_method,
        transaction_reference=tx_ref,
        payment_date=payload.payment_date or now,
        status=PayoutStatus.PAID.value,
        processed_by_user_id=ctx.user.id,
        notes=payload.notes.strip() if payload.notes else None,
        paid_at=now,
    )
    db.add(payout)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate payout transaction reference.",
        ) from exc

    post_payout_paid_entry(db, payout=payout, admin_user_id=ctx.user.id)
    record_financial_audit(
        db,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        action="VENDOR_PAYOUT_RECORDED",
        order_id=payout.order_id,
        payout_id=payout.id,
        detail=f"Recorded manual payout of {req_amt} {payout.currency} (ref {tx_ref}).",
    )
    create_notification(
        db,
        user_id=vp.user_id,
        notification_type=NotificationType.PAYOUT_RECORDED,
        title="Payout recorded",
        body=f"A manual payout of {req_amt} {payout.currency} has been recorded.",
        link_url="/vendor/earnings",
        dedupe_key=f"payout:{payout.id}:recorded",
    )
    db.commit()
    send_notification_email_safe(
        db,
        user_id=vp.user_id,
        subject="Assignment Wale payout recorded",
        body=f"A manual payout of {req_amt} {payout.currency} has been recorded in your account.",
        link_url="/vendor/earnings",
    )
    db.refresh(payout)
    return _serialize_payout(payout, vp.display_name)


@router.get("/admin/finance/refunds", response_model=list[ManualRefundResponse])
def list_admin_refunds(
    _ctx: AdminAuth,
    db: DbSession,
) -> list[ManualRefundResponse]:
    rows = list(db.scalars(select(ManualRefund).order_by(ManualRefund.created_at.desc())))
    return [_serialize_refund(r) for r in rows]


@router.post(
    "/admin/finance/refunds/{refund_id}/verify-destination",
    response_model=ManualRefundResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def verify_admin_refund_destination(
    refund_id: uuid.UUID,
    payload: RefundDestinationVerifyRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> ManualRefundResponse:
    refund = _lock_refund(db, refund_id)
    if refund.status in {RefundStatus.PAID.value, RefundStatus.REJECTED.value}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot verify destination for refund in status {refund.status}.",
        )
    if not refund.destination_ownership_confirmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Client has not confirmed ownership of the refund destination.",
        )
    refund.destination_verified = True
    refund.destination_verified_by_user_id = ctx.user.id
    refund.destination_verified_at = datetime.now(UTC)
    refund.destination_verification_note = payload.verification_note.strip()

    record_financial_audit(
        db,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        action="REFUND_DESTINATION_VERIFIED",
        order_id=refund.order_id,
        refund_id=refund.id,
        detail=(
            f"Admin verified client refund destination "
            f"(type={refund.destination_type})."
        ),
    )
    order_owner = db.scalar(select(Order.client_user_id).where(Order.id == refund.order_id))
    if order_owner is not None:
        create_notification(
            db,
            user_id=order_owner,
            notification_type=NotificationType.REFUND_DESTINATION_VERIFIED,
            title="Refund destination verified",
            body="Your refund destination has been verified by an administrator.",
            link_url=f"/client/orders/{refund.order_id}",
            dedupe_key=f"refund:{refund.id}:dest_verified",
        )
    db.commit()
    db.refresh(refund)
    return _serialize_refund(refund)


@router.post(
    "/admin/finance/refunds/{refund_id}/approve",
    response_model=ManualRefundResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def approve_admin_refund(
    refund_id: uuid.UUID,
    payload: _RefundDecisionRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> ManualRefundResponse:
    refund = _lock_refund(db, refund_id)
    if refund.status != RefundStatus.REQUESTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve refund in status {refund.status}.",
        )
    if not refund.destination_verified:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Client refund destination must be verified by an admin before approval.",
        )
    refund.status = RefundStatus.APPROVED.value
    refund.reviewed_by_user_id = ctx.user.id
    refund.review_reason = payload.review_reason.strip()
    refund.reviewed_at = datetime.now(UTC)

    record_financial_audit(
        db,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        action="REFUND_APPROVED",
        order_id=refund.order_id,
        refund_id=refund.id,
        detail=refund.review_reason,
    )
    order_owner = db.scalar(select(Order.client_user_id).where(Order.id == refund.order_id))
    if order_owner is not None:
        create_notification(
            db,
            user_id=order_owner,
            notification_type=NotificationType.REFUND_APPROVED,
            title="Refund approved",
            body=f"Your refund request of {refund.amount} {refund.currency} was approved.",
            link_url=f"/client/orders/{refund.order_id}",
            dedupe_key=f"refund:{refund.id}:approved",
        )
    db.commit()
    db.refresh(refund)
    return _serialize_refund(refund)


@router.post(
    "/admin/finance/refunds/{refund_id}/reject",
    response_model=ManualRefundResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def reject_admin_refund(
    refund_id: uuid.UUID,
    payload: _RefundDecisionRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> ManualRefundResponse:
    refund = _lock_refund(db, refund_id)
    if refund.status not in {RefundStatus.REQUESTED.value, RefundStatus.APPROVED.value}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject refund in status {refund.status}.",
        )
    refund.status = RefundStatus.REJECTED.value
    refund.reviewed_by_user_id = ctx.user.id
    refund.review_reason = payload.review_reason.strip()
    refund.reviewed_at = datetime.now(UTC)

    record_financial_audit(
        db,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        action="REFUND_REJECTED",
        order_id=refund.order_id,
        refund_id=refund.id,
        detail=refund.review_reason,
    )
    order_owner = db.scalar(select(Order.client_user_id).where(Order.id == refund.order_id))
    if order_owner is not None:
        create_notification(
            db,
            user_id=order_owner,
            notification_type=NotificationType.REFUND_REJECTED,
            title="Refund rejected",
            body="Your refund request was rejected. Review the details on your order page.",
            link_url=f"/client/orders/{refund.order_id}",
            dedupe_key=f"refund:{refund.id}:rejected",
        )
    db.commit()
    db.refresh(refund)
    return _serialize_refund(refund)


@router.post(
    "/admin/finance/refunds/{refund_id}/mark-paid",
    response_model=ManualRefundResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def mark_admin_refund_paid(
    refund_id: uuid.UUID,
    payload: ManualRefundMarkPaidRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> ManualRefundResponse:
    tx_ref = payload.transaction_reference.strip()
    dup = db.scalar(
        select(ManualRefund.id).where(ManualRefund.transaction_reference == tx_ref)
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A refund with this transaction reference already exists.",
        )

    refund = _lock_refund(db, refund_id)
    if refund.status != RefundStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only APPROVED refunds can be marked as PAID.",
        )
    if not refund.destination_verified:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Client refund destination must be verified before marking refund PAID.",
        )
    order = db.get(Order, refund.order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated order not found.",
        )

    now = datetime.now(UTC)
    refund.status = RefundStatus.PAID.value
    refund.transaction_reference = tx_ref
    refund.reviewed_by_user_id = ctx.user.id
    if payload.review_reason:
        refund.review_reason = payload.review_reason.strip()
    refund.paid_at = now
    if refund.reviewed_at is None:
        refund.reviewed_at = now

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate refund transaction reference.",
        ) from exc

    post_refund_paid_entry(db, refund=refund, order=order, admin_user_id=ctx.user.id)
    record_financial_audit(
        db,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        action="REFUND_PAID",
        order_id=order.id,
        refund_id=refund.id,
        detail=f"Marked manual refund of {refund.amount} {refund.currency} paid (ref {tx_ref}).",
    )
    create_notification(
        db,
        user_id=order.client_user_id,
        notification_type=NotificationType.REFUND_PAID,
        title="Refund paid",
        body=f"Your manual refund of {refund.amount} {refund.currency} has been marked paid.",
        link_url=f"/client/orders/{order.id}",
        dedupe_key=f"refund:{refund.id}:paid",
    )
    db.commit()
    send_notification_email_safe(
        db,
        user_id=order.client_user_id,
        subject=f"Refund paid for order {order.order_number}",
        body=f"Your manual refund of {refund.amount} {refund.currency} has been processed.",
        link_url=f"/client/orders/{order.id}",
    )
    db.refresh(refund)
    return _serialize_refund(refund)


@router.get("/admin/finance/audit-events", response_model=list[FinancialAuditEventResponse])
def list_admin_financial_audit_events(
    _ctx: AdminAuth,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[FinancialAuditEventResponse]:
    rows = list(
        db.scalars(
            select(FinancialAuditEvent)
            .order_by(FinancialAuditEvent.created_at.desc())
            .limit(limit)
        )
    )
    return [FinancialAuditEventResponse.model_validate(r) for r in rows]
