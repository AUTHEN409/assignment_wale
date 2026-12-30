"""Centralized Writer Workload & Capacity Management Service (Sections 15 & 16).

Enforces:
- Hard platform limit of MAX_ACTIVE_ORDERS = 3 per writer.
- Active orders = all statuses except COMPLETED and CANCELLED (DISPUTED continues counting).
- Deadline-dependent & complexity-aware checks before order creation.
- PostgreSQL row-level locking on vendor_profiles to prevent concurrent over-assignment.
- Bulk GROUP BY query for N+1-free marketplace availability sorting.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.order import Order, OrderStatus
from app.models.profile import VendorProfile

MAX_ACTIVE_ORDERS = 3
TERMINAL_STATUSES: frozenset[str] = frozenset(
    {OrderStatus.COMPLETED.value, OrderStatus.CANCELLED.value}
)
HIGH_COMPLEXITY_LEVELS: frozenset[str] = frozenset({"ADVANCED", "EXPERT"})

AvailabilityLabel = Literal["AVAILABLE", "LIMITED_AVAILABILITY", "CURRENTLY_UNAVAILABLE"]


@dataclass(frozen=True)
class WriterCapacityAssessment:
    vendor_profile_id: uuid.UUID
    active_order_count: int
    max_capacity: int
    available_slots: int
    overdue_order_count: int
    is_writer_available: bool
    availability_label: AvailabilityLabel
    can_accept_order: bool
    rejection_reason_code: str | None = None
    rejection_reason: str | None = None
    upcoming_deadlines: list[str] = field(default_factory=list)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def compute_availability_label(
    *, active_order_count: int, is_writer_available: bool
) -> AvailabilityLabel:
    if not is_writer_available or active_order_count >= MAX_ACTIVE_ORDERS:
        return "CURRENTLY_UNAVAILABLE"
    if active_order_count == 0:
        return "AVAILABLE"
    return "LIMITED_AVAILABILITY"


def lock_vendor_for_capacity(db: Session, vendor_profile_id: uuid.UUID) -> VendorProfile | None:
    """Acquire row-level lock on vendor_profiles (SELECT ... FOR UPDATE on PostgreSQL)."""
    stmt = select(VendorProfile).where(VendorProfile.id == vendor_profile_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def get_bulk_active_order_counts(
    db: Session, vendor_ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    """Fetch active order counts for many vendors in ONE grouped SQL query (no N+1)."""
    if not vendor_ids:
        return {}
    rows = db.execute(
        select(Order.vendor_profile_id, func.count(Order.id))
        .where(
            Order.vendor_profile_id.in_(vendor_ids),
            Order.status.not_in(list(TERMINAL_STATUSES)),
        )
        .group_by(Order.vendor_profile_id)
    ).all()
    counts = {vid: int(cnt) for vid, cnt in rows}
    return {vid: counts.get(vid, 0) for vid in vendor_ids}


def evaluate_writer_capacity(
    db: Session,
    vendor_profile_id: uuid.UUID,
    *,
    proposed_deadline_at: datetime | None = None,
    proposed_complexity: str | None = None,
    now: datetime | None = None,
) -> WriterCapacityAssessment:
    """Evaluate hard active-order cap and deadline/complexity feasibility for a writer."""
    ref_now = now or datetime.now(UTC)
    vendor = db.get(VendorProfile, vendor_profile_id)
    is_available = bool(vendor.is_available) if vendor is not None else False

    active_orders = list(
        db.scalars(
            select(Order)
            .where(
                Order.vendor_profile_id == vendor_profile_id,
                Order.status.not_in(list(TERMINAL_STATUSES)),
            )
            .order_by(Order.agreed_deadline_at.asc())
        ).all()
    )
    active_count = len(active_orders)
    available_slots = max(0, MAX_ACTIVE_ORDERS - active_count)
    overdue_count = sum(1 for o in active_orders if _ensure_utc(o.agreed_deadline_at) < ref_now)
    upcoming = [
        _ensure_utc(o.agreed_deadline_at).isoformat()
        for o in active_orders
        if _ensure_utc(o.agreed_deadline_at) >= ref_now
    ]

    label = compute_availability_label(
        active_order_count=active_count, is_writer_available=is_available
    )

    if active_count >= MAX_ACTIVE_ORDERS:
        return WriterCapacityAssessment(
            vendor_profile_id=vendor_profile_id,
            active_order_count=active_count,
            max_capacity=MAX_ACTIVE_ORDERS,
            available_slots=0,
            overdue_order_count=overdue_count,
            is_writer_available=is_available,
            availability_label="CURRENTLY_UNAVAILABLE",
            can_accept_order=False,
            rejection_reason_code="MAX_CAPACITY_REACHED",
            rejection_reason=(
                f"Writer has reached the maximum platform limit of {MAX_ACTIVE_ORDERS} "
                "active orders."
            ),
            upcoming_deadlines=upcoming,
        )

    if not is_available:
        return WriterCapacityAssessment(
            vendor_profile_id=vendor_profile_id,
            active_order_count=active_count,
            max_capacity=MAX_ACTIVE_ORDERS,
            available_slots=available_slots,
            overdue_order_count=overdue_count,
            is_writer_available=False,
            availability_label="CURRENTLY_UNAVAILABLE",
            can_accept_order=False,
            rejection_reason_code="WRITER_UNAVAILABLE",
            rejection_reason="Writer is currently marked unavailable for new orders.",
            upcoming_deadlines=upcoming,
        )

    if proposed_deadline_at is not None:
        prop_dl = _ensure_utc(proposed_deadline_at)
        if overdue_count >= 2 and prop_dl <= ref_now + timedelta(hours=48):
            return WriterCapacityAssessment(
                vendor_profile_id=vendor_profile_id,
                active_order_count=active_count,
                max_capacity=MAX_ACTIVE_ORDERS,
                available_slots=available_slots,
                overdue_order_count=overdue_count,
                is_writer_available=is_available,
                availability_label=label,
                can_accept_order=False,
                rejection_reason_code="OVERDUE_ORDERS_BLOCK",
                rejection_reason=(
                    "Writer currently has multiple overdue orders and cannot accept an "
                    "urgent order due within 48 hours."
                ),
                upcoming_deadlines=upcoming,
            )

        if (
            active_count >= 2
            and (proposed_complexity or "").upper() in HIGH_COMPLEXITY_LEVELS
            and any(
                abs((_ensure_utc(o.agreed_deadline_at) - prop_dl).total_seconds()) <= 86400
                for o in active_orders
            )
        ):
            return WriterCapacityAssessment(
                vendor_profile_id=vendor_profile_id,
                active_order_count=active_count,
                max_capacity=MAX_ACTIVE_ORDERS,
                available_slots=available_slots,
                overdue_order_count=overdue_count,
                is_writer_available=is_available,
                availability_label=label,
                can_accept_order=False,
                rejection_reason_code="DEADLINE_CONFLICT_COMPLEXITY",
                rejection_reason=(
                    "Writer already has two active orders with an overlapping deadline within "
                    "24 hours and cannot accept another high-complexity order."
                ),
                upcoming_deadlines=upcoming,
            )

    return WriterCapacityAssessment(
        vendor_profile_id=vendor_profile_id,
        active_order_count=active_count,
        max_capacity=MAX_ACTIVE_ORDERS,
        available_slots=available_slots,
        overdue_order_count=overdue_count,
        is_writer_available=is_available,
        availability_label=label,
        can_accept_order=True,
        upcoming_deadlines=upcoming,
    )
