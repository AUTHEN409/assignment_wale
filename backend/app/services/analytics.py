"""Phase 13 Role-Based Analytics Service (DB-level aggregation, Decimal money math).

Guarantees:
- Never confuses Gross Transaction Value (GTV) with actual Platform Commission Revenue.
- Uses existing Order, ManualPayment, ManualRefund, VendorPayout & LedgerAccount records.
- Strictly scopes Client and Vendor queries to the authenticated user.
- Compatible with both PostgreSQL and SQLite test databases.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.accounting import (
    AccountType,
    JournalEntry,
    LedgerAccount,
    LedgerDirection,
    LedgerLine,
    ManualRefund,
    PayoutStatus,
    RefundStatus,
    VendorPayout,
)
from app.models.auth import RoleName, User, UserRole
from app.models.manual_payment import ManualPayment, ManualPaymentStatus
from app.models.order import Order, OrderStatus
from app.models.pricing import ServiceCategory
from app.models.profile import VendorProfile, VendorProfileStatus
from app.services.accounting import (
    PLATFORM_COMMISSION_REVENUE_CODE,
    get_account_balance,
    q2,
)


def _apply_date_range(stmt: Any, col: Any, start_date: datetime | None, end_date: datetime | None):
    if start_date is not None:
        stmt = stmt.where(col >= start_date)
    if end_date is not None:
        stmt = stmt.where(col <= end_date)
    return stmt


def _get_account_balance_in_range(
    db: Session,
    account: LedgerAccount,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> Decimal:
    """Compute exact account movement/balance from immutable ledger lines within a date range.

    When both start_date and end_date are None, delegates to lifetime balance calculation.
    ASSET/EXPENSE: DEBIT - CREDIT
    LIABILITY/REVENUE: CREDIT - DEBIT
    """
    if start_date is None and end_date is None:
        return get_account_balance(db, account)

    def _sum_dir(direction: str) -> Decimal:
        stmt = (
            select(func.coalesce(func.sum(LedgerLine.amount), 0))
            .join(JournalEntry, JournalEntry.id == LedgerLine.journal_entry_id)
            .where(
                LedgerLine.account_id == account.id,
                LedgerLine.direction == direction,
            )
        )
        stmt = _apply_date_range(stmt, JournalEntry.created_at, start_date, end_date)
        return q2(db.scalar(stmt) or 0)

    dr_d = _sum_dir(LedgerDirection.DEBIT.value)
    cr_d = _sum_dir(LedgerDirection.CREDIT.value)
    if account.account_type in {AccountType.ASSET.value, AccountType.EXPENSE.value}:
        return q2(dr_d - cr_d)
    return q2(cr_d - dr_d)


def _month_key(dt: datetime | None) -> str:
    if dt is None:
        return "UNKNOWN"
    utc_dt = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    return utc_dt.strftime("%Y-%m")


def _order_status_counts(
    db: Session,
    *,
    client_user_id: uuid.UUID | None = None,
    vendor_profile_id: uuid.UUID | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict[str, int]:
    stmt = select(Order.status, func.count(Order.id)).group_by(Order.status)
    if client_user_id is not None:
        stmt = stmt.where(Order.client_user_id == client_user_id)
    if vendor_profile_id is not None:
        stmt = stmt.where(Order.vendor_profile_id == vendor_profile_id)
    stmt = _apply_date_range(stmt, Order.created_at, start_date, end_date)
    counts = {row[0]: int(row[1]) for row in db.execute(stmt).all()}
    total = sum(counts.values())
    completed = counts.get(OrderStatus.COMPLETED.value, 0)
    cancelled = counts.get(OrderStatus.CANCELLED.value, 0)
    disputed = counts.get(OrderStatus.DISPUTED.value, 0)
    pending = counts.get(OrderStatus.CONFIRMED.value, 0) + counts.get(
        OrderStatus.AWAITING_MATERIAL.value, 0
    )
    active = max(0, total - completed - cancelled)
    return {
        "total": total,
        "pending": pending,
        "active": active,
        "completed": completed,
        "cancelled": cancelled,
        "disputed": disputed,
    }


def _language_breakdown(
    db: Session,
    *,
    client_user_id: uuid.UUID | None = None,
    vendor_profile_id: uuid.UUID | None = None,
    completed_only: bool = False,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[dict[str, Any]]:
    stmt = select(Order.writing_language, func.count(Order.id)).group_by(Order.writing_language)
    if client_user_id is not None:
        stmt = stmt.where(Order.client_user_id == client_user_id)
    if vendor_profile_id is not None:
        stmt = stmt.where(Order.vendor_profile_id == vendor_profile_id)
    if completed_only:
        stmt = stmt.where(Order.status == OrderStatus.COMPLETED.value)
    stmt = _apply_date_range(stmt, Order.created_at, start_date, end_date)
    return [
        {"language": row[0] if row[0] else "UNSPECIFIED", "count": int(row[1])}
        for row in db.execute(stmt).all()
    ]


def _category_breakdown(
    db: Session,
    *,
    client_user_id: uuid.UUID | None = None,
    vendor_profile_id: uuid.UUID | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[dict[str, Any]]:
    stmt = (
        select(ServiceCategory.name, func.count(Order.id))
        .join(ServiceCategory, ServiceCategory.id == Order.service_category_id)
        .group_by(ServiceCategory.name)
    )
    if client_user_id is not None:
        stmt = stmt.where(Order.client_user_id == client_user_id)
    if vendor_profile_id is not None:
        stmt = stmt.where(Order.vendor_profile_id == vendor_profile_id)
    stmt = _apply_date_range(stmt, Order.created_at, start_date, end_date)
    return [{"category": row[0], "count": int(row[1])} for row in db.execute(stmt).all()]


def _monthly_series(
    db: Session,
    *,
    client_user_id: uuid.UUID | None = None,
    vendor_profile_id: uuid.UUID | None = None,
    amount_col: Any,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    paid_only: bool = False,
) -> list[dict[str, Any]]:
    stmt = select(Order.created_at, amount_col)
    if client_user_id is not None:
        stmt = stmt.where(Order.client_user_id == client_user_id)
    if vendor_profile_id is not None:
        stmt = stmt.where(Order.vendor_profile_id == vendor_profile_id)
    if paid_only:
        stmt = stmt.where(Order.payment_status == "SUCCEEDED")
    stmt = _apply_date_range(stmt, Order.created_at, start_date, end_date)
    buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"count": 0, "amount": Decimal("0.00")}
    )
    for dt, amt in db.execute(stmt).all():
        mk = _month_key(dt)
        buckets[mk]["count"] += 1
        buckets[mk]["amount"] = q2(buckets[mk]["amount"] + q2(amt or 0))
    return [
        {"month": k, "count": v["count"], "amount": str(v["amount"])}
        for k, v in sorted(buckets.items())
    ]


# ---------------------------------------------------------------------------
# Admin Analytics
# ---------------------------------------------------------------------------


def get_admin_overview_analytics(
    db: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict[str, Any]:
    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    active_users = int(
        db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0
    )
    total_clients = int(
        db.scalar(
            select(func.count(func.distinct(UserRole.user_id))).where(
                UserRole.role == RoleName.CLIENT.value
            )
        )
        or 0
    )
    total_vendors = int(
        db.scalar(
            select(func.count(func.distinct(UserRole.user_id))).where(
                UserRole.role == RoleName.VENDOR.value
            )
        )
        or 0
    )
    verified_vendors = int(
        db.scalar(
            select(func.count(VendorProfile.id)).where(
                VendorProfile.status == VendorProfileStatus.VERIFIED.value
            )
        )
        or 0
    )
    orders = _order_status_counts(db, start_date=start_date, end_date=end_date)
    # Monthly user registration trend
    u_rows = db.scalars(
        _apply_date_range(select(User.created_at), User.created_at, start_date, end_date)
    )
    reg_buckets: dict[str, int] = defaultdict(int)
    for dt in u_rows:
        reg_buckets[_month_key(dt)] += 1
    return {
        "total_users": total_users,
        "active_users": active_users,
        "inactive_users": total_users - active_users,
        "total_clients": total_clients,
        "total_vendors": total_vendors,
        "verified_vendors": verified_vendors,
        "unverified_vendors": max(0, total_vendors - verified_vendors),
        "orders": orders,
        "monthly_registrations": [
            {"month": k, "count": v} for k, v in sorted(reg_buckets.items())
        ],
    }


def get_admin_finance_analytics(
    db: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict[str, Any]:
    gtv_stmt = _apply_date_range(
        select(func.coalesce(func.sum(ManualPayment.amount), 0)).where(
            ManualPayment.status == ManualPaymentStatus.SUCCEEDED.value
        ),
        ManualPayment.created_at,
        start_date,
        end_date,
    )
    gtv = q2(db.scalar(gtv_stmt) or 0)

    comm_acct = db.scalar(
        select(LedgerAccount).where(LedgerAccount.code == PLATFORM_COMMISSION_REVENUE_CODE)
    )
    platform_commission = (
        _get_account_balance_in_range(
            db, comm_acct, start_date=start_date, end_date=end_date
        )
        if comm_acct
        else Decimal("0.00")
    )

    vendor_gross = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(Order.writer_expected_earnings), 0)).where(
                    Order.status == OrderStatus.COMPLETED.value,
                    Order.payment_status == "SUCCEEDED",
                ),
                Order.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    # Single aggregate query across all WRITER_PAYABLE:* liability accounts (eliminates 2*N N+1).
    payable_rows = db.execute(
        select(LedgerLine.direction, func.coalesce(func.sum(LedgerLine.amount), 0))
        .join(LedgerAccount, LedgerAccount.id == LedgerLine.account_id)
        .where(LedgerAccount.code.like("WRITER_PAYABLE:%"))
        .group_by(LedgerLine.direction)
    ).all()
    payable_by_dir = {row[0]: q2(row[1] or 0) for row in payable_rows}
    vendor_net_payable = q2(
        payable_by_dir.get(LedgerDirection.CREDIT.value, Decimal("0.00"))
        - payable_by_dir.get(LedgerDirection.DEBIT.value, Decimal("0.00"))
    )
    payouts_completed = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(VendorPayout.amount), 0)).where(
                    VendorPayout.status == PayoutStatus.PAID.value
                ),
                VendorPayout.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    pending_payouts = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(VendorPayout.amount), 0)).where(
                    VendorPayout.status.in_(
                        [PayoutStatus.ELIGIBLE.value, PayoutStatus.PROCESSING.value]
                    )
                ),
                VendorPayout.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    refunds_paid = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(ManualRefund.amount), 0)).where(
                    ManualRefund.status == RefundStatus.PAID.value
                ),
                ManualRefund.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    pay_stats_stmt = _apply_date_range(
        select(ManualPayment.status, func.count(ManualPayment.id)).group_by(
            ManualPayment.status
        ),
        ManualPayment.created_at,
        start_date,
        end_date,
    )
    pay_stats = {row[0]: int(row[1]) for row in db.execute(pay_stats_stmt).all()}
    return {
        "currency": "INR",
        "gross_transaction_value": str(gtv),
        "platform_commission_earned": str(platform_commission),
        "vendor_gross_earnings": str(vendor_gross),
        "vendor_net_payable": str(vendor_net_payable),
        "payouts_completed": str(payouts_completed),
        "pending_payouts": str(pending_payouts),
        "refunds_paid": str(refunds_paid),
        "payment_status_counts": pay_stats,
        "monthly_trends": _monthly_series(
            db,
            amount_col=Order.agreed_amount,
            start_date=start_date,
            end_date=end_date,
            paid_only=True,
        ),
    }


def get_admin_orders_analytics(
    db: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict[str, Any]:
    return {
        "counts": _order_status_counts(db, start_date=start_date, end_date=end_date),
        "by_category": _category_breakdown(db, start_date=start_date, end_date=end_date),
        "by_language": _language_breakdown(db, start_date=start_date, end_date=end_date),
        "monthly_trends": _monthly_series(
            db, amount_col=Order.agreed_amount, start_date=start_date, end_date=end_date
        ),
    }


def get_admin_languages_analytics(
    db: Session,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict[str, Any]:
    return {
        "assignments_by_language": _language_breakdown(
            db, start_date=start_date, end_date=end_date
        ),
        "completed_by_language": _language_breakdown(
            db, completed_only=True, start_date=start_date, end_date=end_date
        ),
    }


# ---------------------------------------------------------------------------
# Client Analytics (strictly scoped to client_user_id)
# ---------------------------------------------------------------------------


def get_client_analytics(
    db: Session,
    *,
    client_user_id: uuid.UUID,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict[str, Any]:
    counts = _order_status_counts(
        db, client_user_id=client_user_id, start_date=start_date, end_date=end_date
    )
    total_spending = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(ManualPayment.amount), 0)).where(
                    ManualPayment.client_user_id == client_user_id,
                    ManualPayment.status == ManualPaymentStatus.SUCCEEDED.value,
                ),
                ManualPayment.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    avg_order = q2(total_spending / counts["total"]) if counts["total"] > 0 else Decimal("0.00")
    pending_payments = int(
        db.scalar(
            _apply_date_range(
                select(func.count(ManualPayment.id)).where(
                    ManualPayment.client_user_id == client_user_id,
                    ManualPayment.status.in_(
                        [
                            ManualPaymentStatus.PENDING.value,
                            ManualPaymentStatus.SUBMITTED.value,
                            ManualPaymentStatus.UNDER_REVIEW.value,
                        ]
                    ),
                ),
                ManualPayment.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    refunds_paid = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(ManualRefund.amount), 0))
                .join(Order, Order.id == ManualRefund.order_id)
                .where(
                    Order.client_user_id == client_user_id,
                    ManualRefund.status == RefundStatus.PAID.value,
                ),
                ManualRefund.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    return {
        "currency": "INR",
        "orders": counts,
        "total_spending": str(total_spending),
        "average_order_value": str(avg_order),
        "pending_payments": pending_payments,
        "refunds_paid": str(refunds_paid),
        "by_category": _category_breakdown(
            db, client_user_id=client_user_id, start_date=start_date, end_date=end_date
        ),
        "by_language": _language_breakdown(
            db, client_user_id=client_user_id, start_date=start_date, end_date=end_date
        ),
        "monthly_spending": _monthly_series(
            db,
            client_user_id=client_user_id,
            amount_col=Order.agreed_amount,
            start_date=start_date,
            end_date=end_date,
            paid_only=True,
        ),
    }


# ---------------------------------------------------------------------------
# Vendor Analytics (strictly scoped to vendor_profile_id)
# ---------------------------------------------------------------------------


def get_vendor_analytics(
    db: Session,
    *,
    vendor_profile_id: uuid.UUID,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict[str, Any]:
    counts = _order_status_counts(
        db, vendor_profile_id=vendor_profile_id, start_date=start_date, end_date=end_date
    )
    gross = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(Order.agreed_amount), 0)).where(
                    Order.vendor_profile_id == vendor_profile_id,
                    Order.status == OrderStatus.COMPLETED.value,
                ),
                Order.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    commission = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(Order.platform_commission_amount), 0)).where(
                    Order.vendor_profile_id == vendor_profile_id,
                    Order.status == OrderStatus.COMPLETED.value,
                ),
                Order.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    net = q2(gross - commission)
    payouts_completed = q2(
        db.scalar(
            _apply_date_range(
                select(func.coalesce(func.sum(VendorPayout.amount), 0)).where(
                    VendorPayout.vendor_profile_id == vendor_profile_id,
                    VendorPayout.status == PayoutStatus.PAID.value,
                ),
                VendorPayout.created_at,
                start_date,
                end_date,
            )
        )
        or 0
    )
    completion_rate = (
        round((counts["completed"] / counts["total"]) * 100, 1) if counts["total"] > 0 else 0.0
    )
    return {
        "currency": "INR",
        "orders": counts,
        "gross_order_value": str(gross),
        "platform_commission_deducted": str(commission),
        "net_earnings": str(net),
        "payouts_completed": str(payouts_completed),
        "completion_rate_pct": completion_rate,
        "by_category": _category_breakdown(
            db, vendor_profile_id=vendor_profile_id, start_date=start_date, end_date=end_date
        ),
        "by_language_completed": _language_breakdown(
            db,
            vendor_profile_id=vendor_profile_id,
            completed_only=True,
            start_date=start_date,
            end_date=end_date,
        ),
        "monthly_earnings": _monthly_series(
            db,
            vendor_profile_id=vendor_profile_id,
            amount_col=Order.writer_expected_earnings,
            start_date=start_date,
            end_date=end_date,
            paid_only=True,
        ),
    }
