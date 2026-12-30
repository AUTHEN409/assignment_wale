"""Client & Vendor Order Management endpoints (Phase 6).

Enforces strict authentication, RBAC, CSRF protection on mutations, and
object-level ownership so clients/vendors can only access their own orders.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, require_roles, verify_csrf_token
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.order import (
    DisputeStatus,
    LogisticsStatus,
    Order,
    OrderCancellationRequest,
    OrderDeadlineChange,
    OrderDispute,
    OrderLogistics,
    OrderLogisticsHistory,
    OrderMilestone,
    OrderStatus,
    ReviewDecisionStatus,
)
from app.models.profile import VendorProfile
from app.schemas.order import (
    ClientLogisticsUpdateRequest,
    ClientOrderResponse,
    OrderActionReasonRequest,
    OrderCancellationCreateRequest,
    OrderDeadlineChangeCreateRequest,
    OrderDeadlineChangeReviewRequest,
    OrderDisputeCreateRequest,
    OrderListClientResponse,
    OrderListVendorResponse,
    OrderMilestoneCreateRequest,
    OrderMilestoneUpdateRequest,
    OrderProgressUpdateRequest,
    OrderRevisionRequest,
    VendorOrderResponse,
)
from app.services.capacity import evaluate_writer_capacity
from app.services.orders import (
    TERMINAL_ORDER_STATUSES,
    ensure_utc,
    load_order_with_relations,
    send_order_transition_email_after_commit,
    serialize_order_for_client,
    serialize_order_for_vendor,
    serialize_order_summary_for_client,
    serialize_order_summary_for_vendor,
    transition_order_status,
)

router = APIRouter(tags=["orders"])

ClientAuth = Annotated[AuthContext, Depends(require_roles("CLIENT"))]
VendorAuth = Annotated[AuthContext, Depends(require_roles("VENDOR"))]


def _get_vendor_profile(db: Session, user_id: uuid.UUID) -> VendorProfile:
    profile = db.scalar(select(VendorProfile).where(VendorProfile.user_id == user_id))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor profile not found. Please complete your vendor profile first.",
        )
    return profile


def _require_client_order(
    db: Session, order_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
) -> Order:
    order = load_order_with_relations(db, order_id, lock=lock)
    if order is None or order.client_user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return order


def _require_vendor_order(
    db: Session, order_id: uuid.UUID, vendor_profile_id: uuid.UUID, *, lock: bool = False
) -> Order:
    order = load_order_with_relations(db, order_id, lock=lock)
    if order is None or order.vendor_profile_id != vendor_profile_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return order


# ---------------------------------------------------------------------------
# CLIENT ORDER ENDPOINTS
# ---------------------------------------------------------------------------


@router.get("/client/orders", response_model=OrderListClientResponse)
def list_client_orders(
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
    order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=80)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> OrderListClientResponse:
    base = select(Order).where(Order.client_user_id == ctx.user.id)
    if order_status is not None:
        base = base.where(Order.status == order_status.value)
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
    return OrderListClientResponse(
        items=[serialize_order_summary_for_client(db, o) for o in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/client/orders/{order_id}", response_model=ClientOrderResponse)
def get_client_order(
    order_id: uuid.UUID,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientOrderResponse:
    order = _require_client_order(db, order_id, ctx.user.id)
    return serialize_order_for_client(db, order)


@router.post(
    "/client/orders/{order_id}/confirm-completion",
    response_model=ClientOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def client_confirm_completion(
    order_id: uuid.UUID,
    payload: OrderActionReasonRequest,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientOrderResponse:
    order = _require_client_order(db, order_id, ctx.user.id, lock=True)
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.COMPLETED.value,
        actor_user_id=ctx.user.id,
        actor_role="CLIENT",
        reason=payload.reason or "Client confirmed order completion.",
    )
    db.commit()
    send_order_transition_email_after_commit(
        db, order=order, new_status=OrderStatus.COMPLETED.value
    )
    loaded = _require_client_order(db, order.id, ctx.user.id)
    return serialize_order_for_client(db, loaded)


@router.post(
    "/client/orders/{order_id}/request-revision",
    response_model=ClientOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def client_request_revision(
    order_id: uuid.UUID,
    payload: OrderRevisionRequest,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientOrderResponse:
    order = _require_client_order(db, order_id, ctx.user.id, lock=True)
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.REVISION_REQUESTED.value,
        actor_user_id=ctx.user.id,
        actor_role="CLIENT",
        reason=payload.reason,
    )
    db.commit()
    loaded = _require_client_order(db, order.id, ctx.user.id)
    return serialize_order_for_client(db, loaded)


@router.post(
    "/client/orders/{order_id}/cancel-request",
    response_model=ClientOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def client_request_cancellation(
    order_id: uuid.UUID,
    payload: OrderCancellationCreateRequest,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientOrderResponse:
    order = _require_client_order(db, order_id, ctx.user.id, lock=True)
    if order.status in TERMINAL_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot request cancellation for order in status {order.status}.",
        )
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.CANCEL_REQUESTED.value,
        actor_user_id=ctx.user.id,
        actor_role="CLIENT",
        reason=payload.reason,
    )
    db.add(
        OrderCancellationRequest(
            order_id=order.id,
            requested_by_user_id=ctx.user.id,
            actor_role="CLIENT",
            reason=payload.reason,
            status=ReviewDecisionStatus.PENDING.value,
        )
    )
    db.commit()
    loaded = _require_client_order(db, order.id, ctx.user.id)
    return serialize_order_for_client(db, loaded)


@router.post(
    "/client/orders/{order_id}/disputes",
    response_model=ClientOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def client_open_dispute(
    order_id: uuid.UUID,
    payload: OrderDisputeCreateRequest,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientOrderResponse:
    order = _require_client_order(db, order_id, ctx.user.id, lock=True)
    if order.status in TERMINAL_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot open a dispute for order in status {order.status}.",
        )
    db.add(
        OrderDispute(
            order_id=order.id,
            opened_by_user_id=ctx.user.id,
            opened_by_role="CLIENT",
            reason=payload.reason,
            description=payload.description,
            status=DisputeStatus.OPEN.value,
        )
    )
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.DISPUTED.value,
        actor_user_id=ctx.user.id,
        actor_role="CLIENT",
        reason=f"Dispute opened: {payload.reason}",
    )
    db.commit()
    loaded = _require_client_order(db, order.id, ctx.user.id)
    return serialize_order_for_client(db, loaded)


@router.post(
    "/client/orders/{order_id}/deadline-requests/{change_id}/review",
    response_model=ClientOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def client_review_deadline_change(
    order_id: uuid.UUID,
    change_id: uuid.UUID,
    payload: OrderDeadlineChangeReviewRequest,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientOrderResponse:
    order = _require_client_order(db, order_id, ctx.user.id, lock=True)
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
    loaded = _require_client_order(db, order.id, ctx.user.id)
    return serialize_order_for_client(db, loaded)


@router.put(
    "/client/orders/{order_id}/logistics",
    response_model=ClientOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def client_update_logistics(
    order_id: uuid.UUID,
    payload: ClientLogisticsUpdateRequest,
    ctx: ClientAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ClientOrderResponse:
    order = _require_client_order(db, order_id, ctx.user.id, lock=True)
    if order.status in TERMINAL_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot update logistics for a completed or cancelled order.",
        )
    now = datetime.now(UTC)
    logistics = order.logistics
    if logistics is None:
        logistics = OrderLogistics(order_id=order.id, status=LogisticsStatus.NOT_REQUIRED.value)
        db.add(logistics)
        db.flush()

    prev_status = logistics.status
    logistics.pickup_address = payload.pickup_address
    logistics.pickup_contact_name = payload.pickup_contact_name
    logistics.pickup_contact_phone = payload.pickup_contact_phone
    logistics.preferred_pickup_window = payload.preferred_pickup_window
    logistics.material_description = payload.material_description
    logistics.special_instructions = payload.special_instructions
    logistics.updated_at = now

    if payload.request_pickup and logistics.status in {
        LogisticsStatus.NOT_REQUIRED.value,
        LogisticsStatus.FAILED.value,
        LogisticsStatus.CANCELLED.value,
    }:
        logistics.status = LogisticsStatus.REQUESTED.value
        db.add(
            OrderLogisticsHistory(
                logistics_id=logistics.id,
                order_id=order.id,
                actor_user_id=ctx.user.id,
                previous_status=prev_status,
                new_status=LogisticsStatus.REQUESTED.value,
                notes="Client submitted physical material pickup details.",
                created_at=now,
            )
        )
    db.commit()
    loaded = _require_client_order(db, order.id, ctx.user.id)
    return serialize_order_for_client(db, loaded)


# ---------------------------------------------------------------------------
# VENDOR ORDER ENDPOINTS
# ---------------------------------------------------------------------------


@router.get(
    "/vendor/orders/capacity",
    summary="Get authenticated writer's live workload, active slots, and capacity status",
)
def get_vendor_capacity(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    vendor = _get_vendor_profile(db, ctx.user.id)
    assessment = evaluate_writer_capacity(db, vendor.id)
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


@router.get("/vendor/orders", response_model=OrderListVendorResponse)
def list_vendor_orders(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
    order_status: Annotated[OrderStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=80)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> OrderListVendorResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    base = select(Order).where(Order.vendor_profile_id == vendor.id)
    if order_status is not None:
        base = base.where(Order.status == order_status.value)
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
    return OrderListVendorResponse(
        items=[serialize_order_summary_for_vendor(db, o) for o in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/vendor/orders/{order_id}", response_model=VendorOrderResponse)
def get_vendor_order(
    order_id: uuid.UUID,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id)
    return serialize_order_for_vendor(db, order)


@router.post(
    "/vendor/orders/{order_id}/start",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_start_order(
    order_id: uuid.UUID,
    payload: OrderActionReasonRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id, lock=True)
    if settings.payment_require_before_work and order.payment_status != "SUCCEEDED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Cannot start work until payment is verified by an administrator "
                f"(current payment_status: {order.payment_status})."
            ),
        )
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.IN_PROGRESS.value,
        actor_user_id=ctx.user.id,
        actor_role="VENDOR",
        reason=payload.reason or "Vendor started working on order.",
    )
    db.commit()
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)


@router.post(
    "/vendor/orders/{order_id}/progress",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_update_progress(
    order_id: uuid.UUID,
    payload: OrderProgressUpdateRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id, lock=True)
    if order.status not in {OrderStatus.IN_PROGRESS.value, OrderStatus.REVISION_REQUESTED.value}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot update progress while order is in status {order.status}.",
        )
    order.progress_percentage = payload.progress_percentage
    order.updated_at = datetime.now(UTC)
    db.commit()
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)


@router.post(
    "/vendor/orders/{order_id}/milestones",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_add_milestone(
    order_id: uuid.UUID,
    payload: OrderMilestoneCreateRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id)
    if order.status in TERMINAL_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot add milestones to a completed or cancelled order.",
        )
    db.add(
        OrderMilestone(
            order_id=order.id,
            title=payload.title,
            description=payload.description,
            sort_order=payload.sort_order,
        )
    )
    db.commit()
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)


@router.patch(
    "/vendor/orders/{order_id}/milestones/{milestone_id}",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_toggle_milestone(
    order_id: uuid.UUID,
    milestone_id: uuid.UUID,
    payload: OrderMilestoneUpdateRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id)
    milestone = next((m for m in order.milestones if m.id == milestone_id), None)
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Milestone not found.")
    milestone.is_completed = payload.is_completed
    milestone.completed_at = datetime.now(UTC) if payload.is_completed else None
    db.commit()
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)


@router.post(
    "/vendor/orders/{order_id}/submit",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_submit_order(
    order_id: uuid.UUID,
    payload: OrderActionReasonRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id, lock=True)
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.SUBMITTED.value,
        actor_user_id=ctx.user.id,
        actor_role="VENDOR",
        reason=payload.reason or "Vendor submitted work for client review.",
    )
    db.commit()
    send_order_transition_email_after_commit(
        db, order=order, new_status=OrderStatus.SUBMITTED.value
    )
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)


@router.post(
    "/vendor/orders/{order_id}/respond-revision",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_respond_revision(
    order_id: uuid.UUID,
    payload: OrderActionReasonRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id, lock=True)
    if order.status != OrderStatus.REVISION_REQUESTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order is not currently awaiting revision.",
        )
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.IN_PROGRESS.value,
        actor_user_id=ctx.user.id,
        actor_role="VENDOR",
        reason=payload.reason or "Vendor acknowledged revision request and resumed work.",
    )
    db.commit()
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)


@router.post(
    "/vendor/orders/{order_id}/cancel-request",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_request_cancellation(
    order_id: uuid.UUID,
    payload: OrderCancellationCreateRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id, lock=True)
    if order.status in TERMINAL_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot request cancellation for order in status {order.status}.",
        )
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.CANCEL_REQUESTED.value,
        actor_user_id=ctx.user.id,
        actor_role="VENDOR",
        reason=payload.reason,
    )
    db.add(
        OrderCancellationRequest(
            order_id=order.id,
            requested_by_user_id=ctx.user.id,
            actor_role="VENDOR",
            reason=payload.reason,
            status=ReviewDecisionStatus.PENDING.value,
        )
    )
    db.commit()
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)


@router.post(
    "/vendor/orders/{order_id}/deadline-requests",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_request_deadline_change(
    order_id: uuid.UUID,
    payload: OrderDeadlineChangeCreateRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id, lock=True)
    if order.status in TERMINAL_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot request a deadline change for a completed or cancelled order.",
        )
    requested_dt = ensure_utc(payload.requested_deadline_at)
    if requested_dt <= ensure_utc(order.agreed_deadline_at):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Requested deadline must be later than the current agreed deadline.",
        )
    # Never silently alter agreed_deadline_at; client or admin must approve.
    db.add(
        OrderDeadlineChange(
            order_id=order.id,
            requested_by_user_id=ctx.user.id,
            previous_deadline_at=ensure_utc(order.agreed_deadline_at),
            requested_deadline_at=requested_dt,
            reason=payload.reason,
            status=ReviewDecisionStatus.PENDING.value,
        )
    )
    db.commit()
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)


@router.post(
    "/vendor/orders/{order_id}/disputes",
    response_model=VendorOrderResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def vendor_open_dispute(
    order_id: uuid.UUID,
    payload: OrderDisputeCreateRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorOrderResponse:
    vendor = _get_vendor_profile(db, ctx.user.id)
    order = _require_vendor_order(db, order_id, vendor.id, lock=True)
    if order.status in TERMINAL_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot open a dispute for order in status {order.status}.",
        )
    db.add(
        OrderDispute(
            order_id=order.id,
            opened_by_user_id=ctx.user.id,
            opened_by_role="VENDOR",
            reason=payload.reason,
            description=payload.description,
            status=DisputeStatus.OPEN.value,
        )
    )
    transition_order_status(
        db,
        order=order,
        new_status=OrderStatus.DISPUTED.value,
        actor_user_id=ctx.user.id,
        actor_role="VENDOR",
        reason=f"Dispute opened: {payload.reason}",
    )
    db.commit()
    loaded = _require_vendor_order(db, order.id, vendor.id)
    return serialize_order_for_vendor(db, loaded)
