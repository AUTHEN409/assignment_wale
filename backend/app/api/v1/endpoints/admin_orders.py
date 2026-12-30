"""Admin Order Management, Oversight, Logistics & Dispute endpoints (Phase 6).

All endpoints strictly require ADMIN role. Internal notes and dispute admin_notes
are exclusively available here and never leaked to client/vendor responses.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, require_roles, verify_csrf_token
from app.db.session import get_db
from app.models.auth import AuthAuditEvent
from app.models.order import (
    DisputeStatus,
    LogisticsStatus,
    Order,
    OrderCancellationRequest,
    OrderInternalNote,
    OrderLogistics,
    OrderLogisticsHistory,
    OrderStatus,
    ReviewDecisionStatus,
)
from app.models.profile import VendorProfile
from app.schemas.order import (
    AdminLogisticsUpdateRequest,
    AdminOrderResponse,
    AdminOrderStats,
    AdminOrderStatusChangeRequest,
    OrderCancellationReviewRequest,
    OrderDeadlineChangeReviewRequest,
    OrderDisputeResolveRequest,
    OrderInternalNoteCreateRequest,
    OrderListAdminResponse,
)
from app.services.capacity import evaluate_writer_capacity
from app.services.orders import (
    TERMINAL_ORDER_STATUSES,
    ensure_utc,
    load_order_with_relations,
    send_order_transition_email_after_commit,
    serialize_order_for_admin,
    serialize_order_summary_for_admin,
    sync_order_status_from_logistics,
    transition_order_status,
)

router = APIRouter(prefix="/admin/orders", tags=["admin-orders"])

AdminAuth = Annotated[AuthContext, Depends(require_roles("ADMIN"))]


def _require_order(db: Session, order_id: uuid.UUID, *, lock: bool = False) -> Order:
    order = load_order_with_relations(db, order_id, lock=lock)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return order


def _compute_stats(db: Session) -> AdminOrderStats:
    now = datetime.now(UTC)
    total = db.scalar(select(func.count(Order.id))) or 0
    completed = (
        db.scalar(
            select(func.count(Order.id)).where(Order.status == OrderStatus.COMPLETED.value)
        )
        or 0
    )
    cancelled = (
        db.scalar(
            select(func.count(Order.id)).where(Order.status == OrderStatus.CANCELLED.value)
        )
        or 0
    )
    disputed = (
        db.scalar(
            select(func.count(Order.id)).where(Order.status == OrderStatus.DISPUTED.value)
        )
        or 0
    )
    awaiting_material = (
        db.scalar(
            select(func.count(Order.id)).where(
                Order.status.in_(
                    [
                        OrderStatus.AWAITING_MATERIAL.value,
                        OrderStatus.MATERIAL_PICKUP_SCHEDULED.value,
                        OrderStatus.MATERIAL_IN_TRANSIT.value,
                    ]
                )
            )
        )
        or 0
    )
    overdue = (
        db.scalar(
            select(func.count(Order.id)).where(
                Order.status.not_in(list(TERMINAL_ORDER_STATUSES)),
                Order.agreed_deadline_at < now,
            )
        )
        or 0
    )
    pending_cancellations = (
        db.scalar(
            select(func.count(OrderCancellationRequest.id)).where(
                OrderCancellationRequest.status == ReviewDecisionStatus.PENDING.value
            )
        )
        or 0
    )
    active = max(0, total - completed - cancelled)
    return AdminOrderStats(
        total_orders=total,
        active_orders=active,
        completed_orders=completed,
        cancelled_orders=cancelled,
        disputed_orders=disputed,
        overdue_orders=overdue,
        pending_cancellations=pending_cancellations,
        awaiting_material=awaiting_material,
    )


@router.get(
    "/writers/{vendor_id}/capacity",
    summary="Inspect writer workload and capacity (ADMIN only)",
)
def admin_get_writer_capacity(
    vendor_id: uuid.UUID,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _ = ctx
    if db.get(VendorProfile, vendor_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vendor profile not found."
        )
    assessment = evaluate_writer_capacity(db, vendor_id)
    return {
        "vendor_profile_id": str(assessment.vendor_profile_id),
        "active_order_count": assessment.active_order_count,
        "max_capacity": assessment.max_capacity,
        "available_slots": assessment.available_slots,
        "overdue_order_count": assessment.overdue_order_count,
        "is_writer_available": assessment.is_writer_available,
        "availability_label": assessment.availability_label,
        "can_accept_order": assessment.can_accept_order,
        "rejection_reason_code": assessment.rejection_reason_code,
        "rejection_reason": assessment.rejection_reason,
        "upcoming_deadlines": assessment.upcoming_deadlines,
    }


@router.post(
    "/writers/{vendor_id}/capacity-override-audit",
    dependencies=[Depends(verify_csrf_token)],
    summary=(
        "Record an audit-only note for an exceptional capacity override request "
        "(does NOT bypass the 3-order limit)"
    ),
)
def admin_log_capacity_override(
    vendor_id: uuid.UUID,
    payload: OrderInternalNoteCreateRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    if db.get(VendorProfile, vendor_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vendor profile not found."
        )
    if len(payload.note.strip()) < 10:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Capacity override justification must be at least 10 characters.",
        )
    db.add(
        AuthAuditEvent(
            user_id=ctx.user.id,
            event_type="ADMIN_CAPACITY_OVERRIDE_REQUEST_LOGGED",
            outcome="AUDIT_ONLY",
            metadata_json={
                "vendor_profile_id": str(vendor_id),
                "reason": payload.note.strip()[:240],
                "override_executed": False,
                "capacity_limit_enforced": True,
            },
        )
    )
    db.commit()
    return {
        "status": "audit_recorded_only",
        "override_executed": False,
        "capacity_limit_enforced": True,
        "vendor_profile_id": str(vendor_id),
        "message": (
            "Audit record saved. The platform 3-order active capacity limit remains enforced; "
            "no override was executed."
        ),
    }


@router.get("", response_model=OrderListAdminResponse)
def list_admin_orders(
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
    order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
    overdue: Annotated[bool | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=80)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> OrderListAdminResponse:
    _ = ctx
    base = select(Order)
    if order_status is not None:
        base = base.where(Order.status == order_status.value)
    if overdue is True:
        base = base.where(
            Order.status.not_in(list(TERMINAL_ORDER_STATUSES)),
            Order.agreed_deadline_at < datetime.now(UTC),
        )
    if search and search.strip():
        term = f"%{search.strip()}%"
        base = base.where(Order.order_number.ilike(term) | Order.title.ilike(term))

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = (
        db.scalars(
            base.options(selectinload(Order.logistics))
            .order_by(Order.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return OrderListAdminResponse(
        items=[serialize_order_summary_for_admin(db, o) for o in rows],
        total=total,
        page=page,
        page_size=page_size,
        stats=_compute_stats(db),
    )


@router.get("/{order_id}", response_model=AdminOrderResponse)
def get_admin_order(
    order_id: uuid.UUID,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminOrderResponse:
    _ = ctx
    order = _require_order(db, order_id)
    return serialize_order_for_admin(db, order)


@router.post(
    "/{order_id}/status",
    response_model=AdminOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_change_order_status(
    order_id: uuid.UUID,
    payload: AdminOrderStatusChangeRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminOrderResponse:
    order = _require_order(db, order_id, lock=True)
    transition_order_status(
        db,
        order=order,
        new_status=payload.new_status.value,
        actor_user_id=ctx.user.id,
        actor_role="ADMIN",
        reason=payload.reason,
    )
    db.commit()
    send_order_transition_email_after_commit(
        db, order=order, new_status=payload.new_status.value
    )
    loaded = _require_order(db, order.id)
    return serialize_order_for_admin(db, loaded)


@router.post(
    "/{order_id}/internal-notes",
    response_model=AdminOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_add_internal_note(
    order_id: uuid.UUID,
    payload: OrderInternalNoteCreateRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminOrderResponse:
    order = _require_order(db, order_id)
    db.add(
        OrderInternalNote(
            order_id=order.id,
            author_user_id=ctx.user.id,
            note=payload.note,
        )
    )
    db.commit()
    loaded = _require_order(db, order.id)
    return serialize_order_for_admin(db, loaded)


@router.post(
    "/{order_id}/cancellations/{request_id}/review",
    response_model=AdminOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_review_cancellation(
    order_id: uuid.UUID,
    request_id: uuid.UUID,
    payload: OrderCancellationReviewRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminOrderResponse:
    order = _require_order(db, order_id, lock=True)
    req_obj = next((c for c in order.cancellation_requests if c.id == request_id), None)
    if req_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Cancellation request not found."
        )
    if req_obj.status != ReviewDecisionStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cancellation request has already been reviewed.",
        )

    now = datetime.now(UTC)
    req_obj.status = payload.decision
    req_obj.reviewed_by_user_id = ctx.user.id
    req_obj.review_reason = payload.review_reason
    req_obj.reviewed_at = now

    if payload.decision == "APPROVED":
        transition_order_status(
            db,
            order=order,
            new_status=OrderStatus.CANCELLED.value,
            actor_user_id=ctx.user.id,
            actor_role="ADMIN",
            reason=f"Cancellation approved: {payload.review_reason}",
        )
    elif order.status == OrderStatus.CANCEL_REQUESTED.value:
        transition_order_status(
            db,
            order=order,
            new_status=OrderStatus.IN_PROGRESS.value,
            actor_user_id=ctx.user.id,
            actor_role="ADMIN",
            reason=f"Cancellation rejected: {payload.review_reason}",
        )
    db.commit()
    loaded = _require_order(db, order.id)
    return serialize_order_for_admin(db, loaded)


@router.post(
    "/{order_id}/disputes/{dispute_id}/resolve",
    response_model=AdminOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_resolve_dispute(
    order_id: uuid.UUID,
    dispute_id: uuid.UUID,
    payload: OrderDisputeResolveRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminOrderResponse:
    order = _require_order(db, order_id, lock=True)
    dispute = next((d for d in order.disputes if d.id == dispute_id), None)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found.")

    now = datetime.now(UTC)
    dispute.status = payload.status.value
    dispute.resolution_summary = payload.resolution_summary
    if payload.admin_notes is not None:
        dispute.admin_notes = payload.admin_notes
    restored_status: str | None = None
    if payload.status in {DisputeStatus.RESOLVED, DisputeStatus.CLOSED}:
        dispute.resolved_by_user_id = ctx.user.id
        dispute.resolved_at = now
        if payload.restore_order_status is not None and order.status == OrderStatus.DISPUTED.value:
            restored_status = payload.restore_order_status.value
            transition_order_status(
                db,
                order=order,
                new_status=restored_status,
                actor_user_id=ctx.user.id,
                actor_role="ADMIN",
                reason=f"Dispute {payload.status.value}: {payload.resolution_summary}",
            )
    db.commit()
    if restored_status is not None:
        send_order_transition_email_after_commit(db, order=order, new_status=restored_status)
    loaded = _require_order(db, order.id)
    return serialize_order_for_admin(db, loaded)


@router.post(
    "/{order_id}/deadline-requests/{change_id}/review",
    response_model=AdminOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_review_deadline_change(
    order_id: uuid.UUID,
    change_id: uuid.UUID,
    payload: OrderDeadlineChangeReviewRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminOrderResponse:
    order = _require_order(db, order_id, lock=True)
    change = next((c for c in order.deadline_changes if c.id == change_id), None)
    if change is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Deadline change request not found."
        )
    if change.status != ReviewDecisionStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Deadline change request has already been reviewed.",
        )
    now = datetime.now(UTC)
    change.status = payload.decision
    change.reviewed_by_user_id = ctx.user.id
    change.review_reason = payload.review_reason
    change.reviewed_at = now
    if payload.decision == "APPROVED":
        order.agreed_deadline_at = ensure_utc(change.requested_deadline_at)
        order.updated_at = now
    db.commit()
    loaded = _require_order(db, order.id)
    return serialize_order_for_admin(db, loaded)


@router.put(
    "/{order_id}/logistics",
    response_model=AdminOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_update_logistics(
    order_id: uuid.UUID,
    payload: AdminLogisticsUpdateRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> AdminOrderResponse:
    order = _require_order(db, order_id, lock=True)
    now = datetime.now(UTC)
    logistics = order.logistics
    if logistics is None:
        logistics = OrderLogistics(order_id=order.id, status=LogisticsStatus.NOT_REQUIRED.value)
        db.add(logistics)
        db.flush()

    prev_status = logistics.status
    logistics.status = payload.status.value
    if payload.assigned_handler_name is not None:
        logistics.assigned_handler_name = payload.assigned_handler_name
    if payload.assigned_handler_contact is not None:
        logistics.assigned_handler_contact = payload.assigned_handler_contact
    if payload.pickup_proof_ref is not None:
        logistics.pickup_proof_ref = payload.pickup_proof_ref
    if payload.delivery_proof_ref is not None:
        logistics.delivery_proof_ref = payload.delivery_proof_ref
    if payload.status == LogisticsStatus.PICKED_UP and logistics.picked_up_at is None:
        logistics.picked_up_at = now
    elif (
        payload.status == LogisticsStatus.RECEIVED_BY_WRITER
        and logistics.received_by_writer_at is None
    ):
        logistics.received_by_writer_at = now
    elif payload.status == LogisticsStatus.DELIVERED and logistics.delivered_at is None:
        logistics.delivered_at = now
    logistics.updated_at = now

    proof_ref = payload.delivery_proof_ref or payload.pickup_proof_ref
    db.add(
        OrderLogisticsHistory(
            logistics_id=logistics.id,
            order_id=order.id,
            actor_user_id=ctx.user.id,
            previous_status=prev_status,
            new_status=payload.status.value,
            notes=payload.notes,
            proof_ref=proof_ref,
            created_at=now,
        )
    )
    sync_order_status_from_logistics(
        db,
        order=order,
        logistics_status=payload.status.value,
        actor_user_id=ctx.user.id,
        notes=payload.notes,
    )
    db.commit()
    loaded = _require_order(db, order.id)
    return serialize_order_for_admin(db, loaded)
