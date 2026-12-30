"""Phase 8 (Revised) Manual Payment lifecycle & state machine service.

Core invariants:
- ONLY an ADMIN can transition a manual payment to SUCCEEDED.
- Uploading proof alone never marks a payment successful.
- Rejected attempts remain immutable; clients resubmit via a new ManualPayment row.
- Amount is always derived from the immutable Order snapshot (`order.agreed_amount`).
- PostgreSQL row locks prevent duplicate/concurrent approvals.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.manual_payment import (
    ManualPayment,
    ManualPaymentSettings,
    ManualPaymentStatus,
    PaymentStatusHistory,
)
from app.models.order import Order

ALLOWED_MANUAL_PAYMENT_TRANSITIONS: dict[str, frozenset[str]] = {
    ManualPaymentStatus.PENDING.value: frozenset(
        {
            ManualPaymentStatus.SUBMITTED.value,
            ManualPaymentStatus.CANCELLED.value,
            ManualPaymentStatus.FAILED.value,
        }
    ),
    ManualPaymentStatus.SUBMITTED.value: frozenset(
        {
            ManualPaymentStatus.UNDER_REVIEW.value,
            ManualPaymentStatus.SUCCEEDED.value,
            ManualPaymentStatus.REJECTED.value,
            ManualPaymentStatus.CANCELLED.value,
        }
    ),
    ManualPaymentStatus.UNDER_REVIEW.value: frozenset(
        {
            ManualPaymentStatus.SUCCEEDED.value,
            ManualPaymentStatus.REJECTED.value,
            ManualPaymentStatus.FAILED.value,
        }
    ),
    # Terminal for this submission; client resubmits a new payment row after rejection.
    ManualPaymentStatus.REJECTED.value: frozenset(),
    ManualPaymentStatus.FAILED.value: frozenset(),
    ManualPaymentStatus.CANCELLED.value: frozenset(),
    ManualPaymentStatus.SUCCEEDED.value: frozenset(),
}


_UPI_ID_RE = re.compile(r"^[A-Za-z0-9._-]{2,64}@[A-Za-z0-9.-]{2,64}$")


def get_configured_payment_methods(settings_row: ManualPaymentSettings | None) -> list[str]:
    """Return ONLY accepted payment methods whose required instructions are complete."""
    if settings_row is None:
        return []
    ready: list[str] = []
    for method in settings_row.accepted_methods or []:
        if method == "UPI":
            upi_ok = bool(settings_row.upi_id and _UPI_ID_RE.match(settings_row.upi_id.strip()))
            qr_ok = bool(settings_row.upi_qr_url and settings_row.upi_qr_url.strip())
            if upi_ok or qr_ok:
                ready.append("UPI")
        elif method == "BANK_TRANSFER":
            if all(
                bool(val and str(val).strip())
                for val in (
                    settings_row.bank_account_holder,
                    settings_row.bank_name,
                    settings_row.bank_account_number,
                    settings_row.bank_ifsc,
                )
            ):
                ready.append("BANK_TRANSFER")
        elif method == "CASH":
            if settings_row.instructions and len(settings_row.instructions.strip()) >= 10:
                ready.append("CASH")
    return ready


def validate_payment_settings_completeness(
    *,
    is_enabled: bool,
    accepted_methods: list[str],
    upi_id: str | None,
    upi_qr_url: str | None,
    bank_account_holder: str | None,
    bank_name: str | None,
    bank_account_number: str | None,
    bank_ifsc: str | None,
    instructions: str | None,
) -> list[str]:
    """Return human-readable validation errors for incomplete enabled payment methods."""
    if not is_enabled:
        return []
    errors: list[str] = []
    if not accepted_methods:
        errors.append("Select at least one accepted payment method before enabling payments.")
        return errors
    for method in accepted_methods:
        if method == "UPI":
            upi_ok = bool(upi_id and _UPI_ID_RE.match(upi_id.strip()))
            qr_ok = bool(upi_qr_url and upi_qr_url.strip())
            if not (upi_ok or qr_ok):
                errors.append("UPI requires a valid UPI ID (e.g. name@bank) or a UPI QR URL.")
        elif method == "BANK_TRANSFER":
            if not all(
                bool(val and val.strip())
                for val in (bank_account_holder, bank_name, bank_account_number, bank_ifsc)
            ):
                errors.append(
                    "BANK_TRANSFER requires account holder, bank name, account number, and IFSC."
                )
        elif method == "CASH":
            if not instructions or len(instructions.strip()) < 10:
                errors.append(
                    "CASH requires explicit collection instructions (minimum 10 characters)."
                )
    return errors


def is_payment_settings_configured(settings_row: ManualPaymentSettings | None) -> bool:
    """Return True only when admin enabled manual payments and >=1 method is complete."""
    if settings_row is None or not settings_row.is_enabled:
        return False
    return len(get_configured_payment_methods(settings_row)) > 0


def get_or_create_payment_settings(db: Session) -> ManualPaymentSettings:
    row = db.scalar(select(ManualPaymentSettings).limit(1))
    if row is None:
        row = ManualPaymentSettings(
            is_enabled=False,
            accepted_methods=["UPI", "BANK_TRANSFER"],
        )
        db.add(row)
        db.flush()
    return row


def lock_order(db: Session, order_id: uuid.UUID) -> Order | None:
    stmt = select(Order).where(Order.id == order_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def lock_payment(db: Session, payment_id: uuid.UUID) -> ManualPayment | None:
    stmt = select(ManualPayment).where(ManualPayment.id == payment_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def transition_manual_payment(
    db: Session,
    *,
    payment: ManualPayment,
    order: Order,
    new_status: str,
    actor_user_id: uuid.UUID,
    actor_role: str,
    reason: str | None = None,
) -> ManualPayment:
    """Validate and apply a manual payment status transition atomically."""
    if new_status == ManualPaymentStatus.SUCCEEDED.value and actor_role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an administrator can approve a manual payment.",
        )

    allowed = ALLOWED_MANUAL_PAYMENT_TRANSITIONS.get(payment.status, frozenset())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot transition payment from {payment.status} to {new_status}."
            ),
        )

    now = datetime.now(UTC)
    prev = payment.status
    payment.status = new_status
    payment.updated_at = now
    if actor_role == "ADMIN" and new_status in {
        ManualPaymentStatus.SUCCEEDED.value,
        ManualPaymentStatus.REJECTED.value,
        ManualPaymentStatus.UNDER_REVIEW.value,
    }:
        payment.reviewed_by_user_id = actor_user_id
        payment.reviewed_at = now
    if new_status == ManualPaymentStatus.REJECTED.value:
        payment.rejection_reason = reason

    # Sync parent order payment status atomically (never downgrade SUCCEEDED)
    if new_status == ManualPaymentStatus.SUCCEEDED.value:
        order.payment_status = ManualPaymentStatus.SUCCEEDED.value
        order.updated_at = now
    elif order.payment_status != ManualPaymentStatus.SUCCEEDED.value:
        order.payment_status = new_status
        order.updated_at = now

    db.add(
        PaymentStatusHistory(
            payment_id=payment.id,
            order_id=order.id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            previous_status=prev,
            new_status=new_status,
            reason=reason,
            created_at=now,
        )
    )
    return payment
