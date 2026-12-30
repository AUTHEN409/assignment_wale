"""Phase 9 Immutable Double-Entry Accounting Engine.

Guarantees:
- Every JournalEntry MUST balance: SUM(debits) == SUM(credits).
- Strictly Decimal / Numeric(12, 2) arithmetic (zero float math).
- Idempotent posting via unique JournalEntry.idempotency_key.
- Never mutates or deletes posted entries; corrections use reversing entries.
- Locks writer's LedgerAccount / VendorProfile on PostgreSQL before payouts.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.accounting import (
    AccountType,
    FinancialAuditEvent,
    JournalEntry,
    LedgerAccount,
    LedgerDirection,
    LedgerLine,
    ManualRefund,
    PayoutStatus,
    VendorPayout,
)
from app.models.manual_payment import ManualPayment
from app.models.order import Order

PLATFORM_CASH_CODE = "PLATFORM_CASH"
CLIENT_FUNDS_HELD_CODE = "CLIENT_FUNDS_HELD"
PLATFORM_COMMISSION_REVENUE_CODE = "PLATFORM_COMMISSION_REVENUE"
REFUND_PAYABLE_CODE = "REFUND_PAYABLE"


def q2(value: Decimal | str | int) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def writer_payable_code(vendor_profile_id: uuid.UUID) -> str:
    return f"WRITER_PAYABLE:{vendor_profile_id}"


def writer_receivable_code(vendor_profile_id: uuid.UUID) -> str:
    return f"WRITER_RECEIVABLE:{vendor_profile_id}"


def mask_upi_id(upi_id: str | None) -> str | None:
    if not upi_id:
        return None
    parts = upi_id.split("@", 1)
    if len(parts) != 2:
        return "***"
    local, domain = parts
    visible = local[:2] if len(local) > 2 else local[:1]
    return f"{visible}***@{domain}"


def mask_account_number(account_number: str | None) -> str | None:
    if not account_number:
        return None
    clean = account_number.strip()
    if len(clean) <= 4:
        return "****"
    return f"{'*' * (len(clean) - 4)}{clean[-4:]}"


def mask_ifsc_code(ifsc_code: str | None) -> str | None:
    if not ifsc_code:
        return None
    clean = ifsc_code.strip().upper()
    if len(clean) <= 4:
        return "****"
    return f"{clean[:4]}{'*' * (len(clean) - 4)}"


def get_or_create_account(
    db: Session,
    *,
    code: str,
    name: str,
    account_type: AccountType,
    vendor_profile_id: uuid.UUID | None = None,
    currency: str = "INR",
    lock: bool = False,
) -> LedgerAccount:
    stmt = select(LedgerAccount).where(LedgerAccount.code == code)
    if lock and db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    acct = db.scalar(stmt)
    if acct is not None:
        return acct
    acct = LedgerAccount(
        code=code,
        name=name,
        account_type=account_type.value,
        vendor_profile_id=vendor_profile_id,
        currency=currency,
        is_active=True,
    )
    db.add(acct)
    db.flush()
    return acct


def ensure_platform_accounts(db: Session, currency: str = "INR") -> dict[str, LedgerAccount]:
    return {
        PLATFORM_CASH_CODE: get_or_create_account(
            db,
            code=PLATFORM_CASH_CODE,
            name="Platform Cash / Bank / UPI",
            account_type=AccountType.ASSET,
            currency=currency,
        ),
        CLIENT_FUNDS_HELD_CODE: get_or_create_account(
            db,
            code=CLIENT_FUNDS_HELD_CODE,
            name="Client Funds Held (Escrow Liability)",
            account_type=AccountType.LIABILITY,
            currency=currency,
        ),
        PLATFORM_COMMISSION_REVENUE_CODE: get_or_create_account(
            db,
            code=PLATFORM_COMMISSION_REVENUE_CODE,
            name="Platform Commission Revenue",
            account_type=AccountType.REVENUE,
            currency=currency,
        ),
        REFUND_PAYABLE_CODE: get_or_create_account(
            db,
            code=REFUND_PAYABLE_CODE,
            name="Client Refund Payable",
            account_type=AccountType.LIABILITY,
            currency=currency,
        ),
    }


def get_account_balance(db: Session, account: LedgerAccount) -> Decimal:
    """Compute exact account balance from immutable ledger_lines.

    ASSET/EXPENSE: DEBIT - CREDIT
    LIABILITY/REVENUE: CREDIT - DEBIT
    """
    dr = db.scalar(
        select(func.coalesce(func.sum(LedgerLine.amount), 0)).where(
            LedgerLine.account_id == account.id,
            LedgerLine.direction == LedgerDirection.DEBIT.value,
        )
    )
    cr = db.scalar(
        select(func.coalesce(func.sum(LedgerLine.amount), 0)).where(
            LedgerLine.account_id == account.id,
            LedgerLine.direction == LedgerDirection.CREDIT.value,
        )
    )
    dr_d = q2(dr or 0)
    cr_d = q2(cr or 0)
    if account.account_type in {AccountType.ASSET.value, AccountType.EXPENSE.value}:
        return q2(dr_d - cr_d)
    return q2(cr_d - dr_d)


def post_journal_entry(
    db: Session,
    *,
    entry_type: str,
    idempotency_key: str,
    description: str,
    lines: list[tuple[LedgerAccount, LedgerDirection, Decimal]],
    order_id: uuid.UUID | None = None,
    payment_id: uuid.UUID | None = None,
    payout_id: uuid.UUID | None = None,
    refund_id: uuid.UUID | None = None,
    reverses_entry_id: uuid.UUID | None = None,
    created_by_user_id: uuid.UUID | None = None,
    currency: str = "INR",
) -> JournalEntry:
    """Post a balanced, immutable double-entry JournalEntry (idempotent)."""
    existing = db.scalar(
        select(JournalEntry).where(JournalEntry.idempotency_key == idempotency_key)
    )
    if existing is not None:
        return existing

    # Filter out zero lines (e.g. 0% commission orders)
    active_lines = [(acct, d, q2(amt)) for acct, d, amt in lines if q2(amt) > Decimal("0.00")]
    if len(active_lines) < 2:
        raise ValueError("A journal entry requires at least two non-zero lines.")

    total_dr = sum(
        (amt for _, d, amt in active_lines if d == LedgerDirection.DEBIT), Decimal("0.00")
    )
    total_cr = sum(
        (amt for _, d, amt in active_lines if d == LedgerDirection.CREDIT), Decimal("0.00")
    )
    if q2(total_dr) != q2(total_cr):
        raise ValueError(f"Unbalanced journal entry: DR={total_dr} != CR={total_cr}")

    now = datetime.now(UTC)
    entry = JournalEntry(
        entry_type=entry_type,
        idempotency_key=idempotency_key,
        order_id=order_id,
        payment_id=payment_id,
        payout_id=payout_id,
        refund_id=refund_id,
        reverses_entry_id=reverses_entry_id,
        description=description,
        created_by_user_id=created_by_user_id,
        created_at=now,
    )
    db.add(entry)
    db.flush()

    for acct, direction, amt in active_lines:
        db.add(
            LedgerLine(
                journal_entry_id=entry.id,
                account_id=acct.id,
                direction=direction.value,
                amount=amt,
                currency=currency,
                created_at=now,
            )
        )
    db.flush()
    return entry


def record_financial_audit(
    db: Session,
    *,
    actor_user_id: uuid.UUID | None,
    actor_role: str,
    action: str,
    order_id: uuid.UUID | None = None,
    payout_id: uuid.UUID | None = None,
    refund_id: uuid.UUID | None = None,
    detail: str | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> None:
    db.add(
        FinancialAuditEvent(
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            order_id=order_id,
            payout_id=payout_id,
            refund_id=refund_id,
            detail=detail,
            metadata_json=metadata_json,
        )
    )


def post_payment_verified_entry(
    db: Session, *, payment: ManualPayment, order: Order, admin_user_id: uuid.UUID
) -> JournalEntry:
    """DR PLATFORM_CASH / CR CLIENT_FUNDS_HELD when admin verifies client payment."""
    accts = ensure_platform_accounts(db, currency=order.currency)
    amt = q2(payment.amount)
    entry = post_journal_entry(
        db,
        entry_type="CLIENT_PAYMENT_VERIFIED",
        idempotency_key=f"payment_verified:{payment.id}",
        description=f"Verified manual payment for order {order.order_number}.",
        lines=[
            (accts[PLATFORM_CASH_CODE], LedgerDirection.DEBIT, amt),
            (accts[CLIENT_FUNDS_HELD_CODE], LedgerDirection.CREDIT, amt),
        ],
        order_id=order.id,
        payment_id=payment.id,
        created_by_user_id=admin_user_id,
        currency=order.currency,
    )
    record_financial_audit(
        db,
        actor_user_id=admin_user_id,
        actor_role="ADMIN",
        action="PAYMENT_LEDGER_POSTED",
        order_id=order.id,
        detail=f"Posted verified payment {amt} {order.currency}.",
    )
    return entry


def post_order_completed_entry(
    db: Session, *, order: Order, actor_user_id: uuid.UUID | None
) -> JournalEntry | None:
    """Recognize commission revenue & writer payable when a PAID order completes."""
    if order.payment_status != "SUCCEEDED":
        return None
    accts = ensure_platform_accounts(db, currency=order.currency)
    writer_acct = get_or_create_account(
        db,
        code=writer_payable_code(order.vendor_profile_id),
        name=f"Writer Payable ({order.vendor_profile_id})",
        account_type=AccountType.LIABILITY,
        vendor_profile_id=order.vendor_profile_id,
        currency=order.currency,
    )
    agreed = q2(order.agreed_amount)
    commission = q2(order.platform_commission_amount)
    writer_net = q2(order.writer_expected_earnings)
    # Ensure exact rounding match against immutable order snapshot
    if q2(commission + writer_net) != agreed:
        writer_net = q2(agreed - commission)
    entry = post_journal_entry(
        db,
        entry_type="ORDER_COMPLETION_RECOGNITION",
        idempotency_key=f"order_completed:{order.id}",
        description=(
            f"Order {order.order_number} completed: commission & writer payable recognized."
        ),
        lines=[
            (accts[CLIENT_FUNDS_HELD_CODE], LedgerDirection.DEBIT, agreed),
            (accts[PLATFORM_COMMISSION_REVENUE_CODE], LedgerDirection.CREDIT, commission),
            (writer_acct, LedgerDirection.CREDIT, writer_net),
        ],
        order_id=order.id,
        created_by_user_id=actor_user_id,
        currency=order.currency,
    )
    # Automatically offset any outstanding WRITER_RECEIVABLE from prior post-payout refunds.
    recover_writer_receivable(
        db,
        vendor_profile_id=order.vendor_profile_id,
        order_id=order.id,
        order_number=order.order_number,
        actor_user_id=actor_user_id,
        currency=order.currency,
    )
    return entry


def recover_writer_receivable(
    db: Session,
    *,
    vendor_profile_id: uuid.UUID,
    order_id: uuid.UUID | None = None,
    order_number: str | None = None,
    idempotency_key: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    currency: str = "INR",
) -> JournalEntry | None:
    """Offset outstanding WRITER_RECEIVABLE against available WRITER_PAYABLE balance.

    Posts a separate balanced, immutable WRITER_RECEIVABLE_RECOVERY journal entry:
      DR WRITER_PAYABLE:{vendor_id}
      CR WRITER_RECEIVABLE:{vendor_id}
    """
    idem_key = idempotency_key or (
        f"receivable_recovery:{order_id}" if order_id else None
    )
    if idem_key is not None:
        existing = db.scalar(
            select(JournalEntry).where(JournalEntry.idempotency_key == idem_key)
        )
        if existing is not None:
            return existing

    receivable_acct = get_or_create_account(
        db,
        code=writer_receivable_code(vendor_profile_id),
        name=f"Writer Receivable ({vendor_profile_id})",
        account_type=AccountType.ASSET,
        vendor_profile_id=vendor_profile_id,
        currency=currency,
        lock=True,
    )
    rec_bal = max(Decimal("0.00"), get_account_balance(db, receivable_acct))
    if rec_bal <= Decimal("0.00"):
        return None

    writer_acct = get_or_create_account(
        db,
        code=writer_payable_code(vendor_profile_id),
        name=f"Writer Payable ({vendor_profile_id})",
        account_type=AccountType.LIABILITY,
        vendor_profile_id=vendor_profile_id,
        currency=currency,
        lock=True,
    )
    pay_bal = max(Decimal("0.00"), get_account_balance(db, writer_acct))
    offset = min(rec_bal, pay_bal)
    if offset <= Decimal("0.00"):
        return None

    label = f"order {order_number}" if order_number else "available earnings"
    key = idem_key or f"receivable_recovery:{vendor_profile_id}:{uuid.uuid4()}"
    entry = post_journal_entry(
        db,
        entry_type="WRITER_RECEIVABLE_RECOVERY",
        idempotency_key=key,
        description=(
            f"Recovered {offset} {currency} from {label} to offset prior post-payout refund."
        ),
        lines=[
            (writer_acct, LedgerDirection.DEBIT, offset),
            (receivable_acct, LedgerDirection.CREDIT, offset),
        ],
        order_id=order_id,
        created_by_user_id=actor_user_id,
        currency=currency,
    )
    record_financial_audit(
        db,
        actor_user_id=actor_user_id,
        actor_role="SYSTEM" if actor_user_id is None else "USER",
        action="WRITER_RECEIVABLE_RECOVERED",
        order_id=order_id,
        detail=f"Recovered {offset} {currency} from writer payable against receivable.",
    )
    return entry


def post_payout_paid_entry(
    db: Session, *, payout: VendorPayout, admin_user_id: uuid.UUID
) -> JournalEntry:
    """DR WRITER_PAYABLE / CR PLATFORM_CASH after admin manually transfers payout."""
    accts = ensure_platform_accounts(db, currency=payout.currency)
    writer_acct = get_or_create_account(
        db,
        code=writer_payable_code(payout.vendor_profile_id),
        name=f"Writer Payable ({payout.vendor_profile_id})",
        account_type=AccountType.LIABILITY,
        vendor_profile_id=payout.vendor_profile_id,
        currency=payout.currency,
        lock=True,
    )
    amt = q2(payout.amount)
    return post_journal_entry(
        db,
        entry_type="VENDOR_PAYOUT_PAID",
        idempotency_key=f"payout_paid:{payout.id}",
        description=(
            f"Manual writer payout ({payout.payment_method}) ref {payout.transaction_reference}."
        ),
        lines=[
            (writer_acct, LedgerDirection.DEBIT, amt),
            (accts[PLATFORM_CASH_CODE], LedgerDirection.CREDIT, amt),
        ],
        order_id=payout.order_id,
        payout_id=payout.id,
        created_by_user_id=admin_user_id,
        currency=payout.currency,
    )


def post_refund_paid_entry(
    db: Session, *, refund: ManualRefund, order: Order, admin_user_id: uuid.UUID
) -> JournalEntry:
    """Post balanced refund journal when admin completes manual refund transfer."""
    accts = ensure_platform_accounts(db, currency=refund.currency)
    amt = q2(refund.amount)
    if order.status == "COMPLETED":
        # Proportional reversal of commission & writer payable based on order snapshot
        agreed = q2(order.agreed_amount)
        ratio = (amt / agreed) if agreed > 0 else Decimal("0")
        comm_rev = q2(q2(order.platform_commission_amount) * ratio)
        writer_rev = q2(amt - comm_rev)
        writer_acct = get_or_create_account(
            db,
            code=writer_payable_code(order.vendor_profile_id),
            name=f"Writer Payable ({order.vendor_profile_id})",
            account_type=AccountType.LIABILITY,
            vendor_profile_id=order.vendor_profile_id,
            currency=order.currency,
            lock=True,
        )
        # Never allow WRITER_PAYABLE to go negative: reverse up to available payable,
        # and book any already-paid excess as an explicit WRITER_RECEIVABLE (ASSET).
        payable_bal = max(Decimal("0.00"), get_account_balance(db, writer_acct))
        payable_offset = min(writer_rev, payable_bal)
        receivable_excess = q2(writer_rev - payable_offset)
        lines: list[tuple[LedgerAccount, LedgerDirection, Decimal]] = [
            (accts[PLATFORM_COMMISSION_REVENUE_CODE], LedgerDirection.DEBIT, comm_rev),
            (writer_acct, LedgerDirection.DEBIT, payable_offset),
        ]
        if receivable_excess > Decimal("0.00"):
            receivable_acct = get_or_create_account(
                db,
                code=writer_receivable_code(order.vendor_profile_id),
                name=f"Writer Receivable ({order.vendor_profile_id})",
                account_type=AccountType.ASSET,
                vendor_profile_id=order.vendor_profile_id,
                currency=order.currency,
                lock=True,
            )
            lines.append((receivable_acct, LedgerDirection.DEBIT, receivable_excess))
        lines.append((accts[PLATFORM_CASH_CODE], LedgerDirection.CREDIT, amt))
    else:
        lines = [
            (accts[CLIENT_FUNDS_HELD_CODE], LedgerDirection.DEBIT, amt),
            (accts[PLATFORM_CASH_CODE], LedgerDirection.CREDIT, amt),
        ]
    return post_journal_entry(
        db,
        entry_type="CLIENT_REFUND_PAID",
        idempotency_key=f"refund_paid:{refund.id}",
        description=(
            f"Manual client refund for order {order.order_number} "
            f"ref {refund.transaction_reference}."
        ),
        lines=lines,
        order_id=order.id,
        payment_id=refund.payment_id,
        refund_id=refund.id,
        created_by_user_id=admin_user_id,
        currency=refund.currency,
    )


def get_recovery_history(
    db: Session,
    *,
    vendor_profile_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Return traceable journal history for WRITER_RECEIVABLE additions and recoveries."""
    acct_stmt = select(LedgerAccount.id).where(LedgerAccount.code.like("WRITER_RECEIVABLE:%"))
    if vendor_profile_id is not None:
        acct_stmt = acct_stmt.where(LedgerAccount.vendor_profile_id == vendor_profile_id)
    acct_ids = list(db.scalars(acct_stmt))
    if not acct_ids:
        return []
    rows = db.execute(
        select(JournalEntry, LedgerLine)
        .join(LedgerLine, LedgerLine.journal_entry_id == JournalEntry.id)
        .where(LedgerLine.account_id.in_(acct_ids))
        .order_by(JournalEntry.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "journal_entry_id": entry.id,
            "entry_type": entry.entry_type,
            "order_id": entry.order_id,
            "refund_id": entry.refund_id,
            "amount": q2(line.amount),
            "currency": line.currency,
            "description": entry.description,
            "created_at": entry.created_at,
        }
        for entry, line in rows
    ]


def get_writer_earnings_summary(
    db: Session, vendor_profile_id: uuid.UUID, currency: str = "INR"
) -> dict[str, Any]:
    """Compute exact unhidden earnings strictly from Order snapshots & immutable ledger lines."""
    writer_acct = get_or_create_account(
        db,
        code=writer_payable_code(vendor_profile_id),
        name=f"Writer Payable ({vendor_profile_id})",
        account_type=AccountType.LIABILITY,
        vendor_profile_id=vendor_profile_id,
        currency=currency,
    )
    receivable_acct = get_or_create_account(
        db,
        code=writer_receivable_code(vendor_profile_id),
        name=f"Writer Receivable ({vendor_profile_id})",
        account_type=AccountType.ASSET,
        vendor_profile_id=vendor_profile_id,
        currency=currency,
    )
    available = max(Decimal("0.00"), get_account_balance(db, writer_acct))
    outstanding_recoverable = max(Decimal("0.00"), get_account_balance(db, receivable_acct))
    recovered_total = q2(
        db.scalar(
            select(func.coalesce(func.sum(LedgerLine.amount), 0))
            .join(JournalEntry, JournalEntry.id == LedgerLine.journal_entry_id)
            .where(
                LedgerLine.account_id == receivable_acct.id,
                LedgerLine.direction == LedgerDirection.CREDIT.value,
                JournalEntry.entry_type == "WRITER_RECEIVABLE_RECOVERY",
            )
        )
        or 0
    )
    paid = q2(
        db.scalar(
            select(func.coalesce(func.sum(VendorPayout.amount), 0)).where(
                VendorPayout.vendor_profile_id == vendor_profile_id,
                VendorPayout.status == PayoutStatus.PAID.value,
            )
        )
        or 0
    )
    # Pending earnings = paid non-completed orders not yet recognized in ledger
    pending = q2(
        db.scalar(
            select(func.coalesce(func.sum(Order.writer_expected_earnings), 0)).where(
                Order.vendor_profile_id == vendor_profile_id,
                Order.payment_status == "SUCCEEDED",
                Order.status.not_in(["COMPLETED", "CANCELLED"]),
            )
        )
        or 0
    )
    # True net earnings after refunds & post-payout recovery obligations
    total_earned = q2(available + paid - outstanding_recoverable)
    return {
        "total_earnings": total_earned,
        "pending_earnings": pending,
        "available_payout_balance": available,
        "outstanding_recoverable_balance": outstanding_recoverable,
        "recovered_from_future_earnings": recovered_total,
        "paid_earnings": paid,
        "recovery_history": get_recovery_history(db, vendor_profile_id=vendor_profile_id),
    }
