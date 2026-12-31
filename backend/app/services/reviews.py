"""Phase 14 Review & Rating service helpers (bulk aggregation, edit window, anonymization)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.review import OrderReview

REVIEW_EDIT_WINDOW_DAYS = 7


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def review_edit_window_ends_at(created_at: datetime) -> datetime:
    return _as_utc(created_at) + timedelta(days=REVIEW_EDIT_WINDOW_DAYS)


def is_review_editable(created_at: datetime, now: datetime | None = None) -> bool:
    current = now if now is not None else datetime.now(UTC)
    return _as_utc(current) <= review_edit_window_ends_at(created_at)


def anonymize_reviewer_name(full_name: str | None) -> str:
    if not full_name or not full_name.strip():
        return "Verified Client"
    parts = full_name.strip().split()
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0].upper()}."


def get_bulk_writer_ratings(
    db: Session, vendor_profile_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[float | None, int]]:
    """Return {vendor_profile_id: (average_rating, review_count)} in one GROUP BY query.

    Hidden reviews are strictly excluded from public averages and counts.
    """
    if not vendor_profile_ids:
        return {}
    rows = db.execute(
        select(
            OrderReview.vendor_profile_id,
            func.avg(OrderReview.rating),
            func.count(OrderReview.id),
        )
        .where(
            OrderReview.vendor_profile_id.in_(vendor_profile_ids),
            OrderReview.is_hidden.is_(False),
        )
        .group_by(OrderReview.vendor_profile_id)
    ).all()
    result: dict[uuid.UUID, tuple[float | None, int]] = {}
    for vid, avg_val, count_val in rows:
        cnt = int(count_val or 0)
        avg = round(float(avg_val), 2) if (avg_val is not None and cnt > 0) else None
        result[vid] = (avg, cnt)
    return result
