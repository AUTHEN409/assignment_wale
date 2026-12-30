"""Phase 6 Order Management state machine, creation hook, and role-safe serializers.

Guarantees:
- 1 accepted quotation -> at most 1 order (checked + DB UNIQUE constraint).
- Immutable requirements_snapshot and pricing_snapshot copied at order creation.
- Centralized ALLOWED_TRANSITIONS state machine keyed by current status & actor role.
- Strict role-based serialization:
  - Clients/vendors NEVER see order_internal_notes or OrderDispute.admin_notes.
  - Vendors only see logistics pickup address/contact when physical handling is active.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.order import (
    LogisticsStatus,
    Order,
    OrderCancellationRequest,
    OrderDeadlineChange,
    OrderDispute,
    OrderInternalNote,
    OrderLogistics,
    OrderLogisticsHistory,
    OrderMilestone,
    OrderStatus,
    OrderStatusHistory,
)
from app.models.pricing import Quotation, QuotationRequest, ServiceCategory
from app.models.profile import ClientProfile, VendorProfile
from app.schemas.order import (
    AdminOrderResponse,
    ClientOrderResponse,
    OrderAdminSummaryResponse,
    OrderCancellationRequestResponse,
    OrderDeadlineChangeResponse,
    OrderDisputeAdminResponse,
    OrderDisputePublicResponse,
    OrderInternalNoteResponse,
    OrderLogisticsAdminResponse,
    OrderLogisticsClientResponse,
    OrderLogisticsHistoryResponse,
    OrderLogisticsVendorResponse,
    OrderMilestoneResponse,
    OrderStatusHistoryResponse,
    OrderSummaryBase,
    OrderVendorSummaryResponse,
    VendorOrderResponse,
)
from app.services.accounting import post_order_completed_entry
from app.services.capacity import (
    evaluate_writer_capacity,
    lock_vendor_for_capacity,
)

TERMINAL_ORDER_STATUSES: frozenset[str] = frozenset(
    {OrderStatus.COMPLETED.value, OrderStatus.CANCELLED.value}
)

# Logistics states where physical handling requires vendor visibility of pickup details.
VENDOR_VISIBLE_LOGISTICS_STATUSES: frozenset[str] = frozenset(
    {
        LogisticsStatus.SCHEDULED.value,
        LogisticsStatus.PICKED_UP.value,
        LogisticsStatus.IN_TRANSIT.value,
        LogisticsStatus.RECEIVED_BY_WRITER.value,
        LogisticsStatus.RETURN_REQUESTED.value,
        LogisticsStatus.RETURN_SCHEDULED.value,
        LogisticsStatus.RETURN_IN_TRANSIT.value,
    }
)

# Centralized state machine: actor_role -> current_status -> allowed next statuses.
ALLOWED_TRANSITIONS: dict[str, dict[str, frozenset[str]]] = {
    "CLIENT": {
        OrderStatus.SUBMITTED.value: frozenset(
            {
                OrderStatus.COMPLETED.value,
                OrderStatus.REVISION_REQUESTED.value,
                OrderStatus.DISPUTED.value,
            }
        ),
        OrderStatus.CONFIRMED.value: frozenset(
            {OrderStatus.CANCEL_REQUESTED.value, OrderStatus.DISPUTED.value}
        ),
        OrderStatus.AWAITING_MATERIAL.value: frozenset(
            {OrderStatus.CANCEL_REQUESTED.value, OrderStatus.DISPUTED.value}
        ),
        OrderStatus.MATERIAL_PICKUP_SCHEDULED.value: frozenset(
            {OrderStatus.CANCEL_REQUESTED.value, OrderStatus.DISPUTED.value}
        ),
        OrderStatus.MATERIAL_IN_TRANSIT.value: frozenset(
            {OrderStatus.CANCEL_REQUESTED.value, OrderStatus.DISPUTED.value}
        ),
        OrderStatus.MATERIAL_RECEIVED.value: frozenset(
            {OrderStatus.CANCEL_REQUESTED.value, OrderStatus.DISPUTED.value}
        ),
        OrderStatus.IN_PROGRESS.value: frozenset(
            {OrderStatus.CANCEL_REQUESTED.value, OrderStatus.DISPUTED.value}
        ),
        OrderStatus.REVISION_REQUESTED.value: frozenset(
            {OrderStatus.CANCEL_REQUESTED.value, OrderStatus.DISPUTED.value}
        ),
    },
    "VENDOR": {
        OrderStatus.CONFIRMED.value: frozenset(
            {
                OrderStatus.IN_PROGRESS.value,
                OrderStatus.AWAITING_MATERIAL.value,
                OrderStatus.CANCEL_REQUESTED.value,
                OrderStatus.DISPUTED.value,
            }
        ),
        OrderStatus.MATERIAL_RECEIVED.value: frozenset(
            {
                OrderStatus.IN_PROGRESS.value,
                OrderStatus.CANCEL_REQUESTED.value,
                OrderStatus.DISPUTED.value,
            }
        ),
        OrderStatus.IN_PROGRESS.value: frozenset(
            {
                OrderStatus.SUBMITTED.value,
                OrderStatus.CANCEL_REQUESTED.value,
                OrderStatus.DISPUTED.value,
            }
        ),
        OrderStatus.REVISION_REQUESTED.value: frozenset(
            {
                OrderStatus.IN_PROGRESS.value,
                OrderStatus.SUBMITTED.value,
                OrderStatus.DISPUTED.value,
            }
        ),
    },
    # Admin can intervene across non-terminal states; mandatory reason enforced by endpoint.
    "ADMIN": {
        s.value: frozenset(t.value for t in OrderStatus if t.value != s.value)
        for s in OrderStatus
        if s.value not in TERMINAL_ORDER_STATUSES
    },
}


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite) to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def is_order_overdue(order: Order, *, now: datetime | None = None) -> bool:
    """Return True if deadline has passed and order is not yet completed or cancelled."""
    if order.status in TERMINAL_ORDER_STATUSES:
        return False
    ref = now or datetime.now(UTC)
    return ensure_utc(order.agreed_deadline_at) < ref


def generate_order_number() -> str:
    """Generate a unique human-readable order number (AW-YYYYMMDD-XXXXXX)."""
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    token = secrets.token_hex(3).upper()
    return f"AW-{date_part}-{token}"


def _build_unique_order_number(db: Session) -> str:
    for _ in range(10):
        candidate = generate_order_number()
        exists = db.scalar(select(Order.id).where(Order.order_number == candidate))
        if exists is None:
            return candidate
    return f"AW-{datetime.now(UTC).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


def build_requirements_snapshot(req_obj: QuotationRequest) -> dict[str, Any]:
    """Capture immutable copy of client assignment requirements at order creation."""
    return {
        "title": req_obj.title,
        "subject": req_obj.subject,
        "work_mode": req_obj.work_mode,
        "page_count": req_obj.page_count,
        "word_count": req_obj.word_count,
        "estimated_hours": (
            str(req_obj.estimated_hours) if req_obj.estimated_hours is not None else None
        ),
        "complexity_level": req_obj.complexity_level,
        "deadline_at": ensure_utc(req_obj.deadline_at).isoformat(),
        "additional_instructions": req_obj.additional_instructions,
        "service_address": req_obj.service_address,
        "service_city": req_obj.service_city,
        "service_state": req_obj.service_state,
        "service_pin_code": req_obj.service_pin_code,
        "service_landmark": req_obj.service_landmark,
    }


def create_order_from_accepted_quotation(
    db: Session,
    *,
    quote: Quotation,
    req_obj: QuotationRequest,
    actor_user_id: uuid.UUID,
    bypass_capacity_check: bool = False,
) -> Order:
    """Idempotently create exactly one Order from an accepted Quotation.

    Caller must hold the transaction (and row lock on QuotationRequest where supported).
    Enforces hard writer capacity limits under a vendor row lock (SELECT ... FOR UPDATE).
    Does not commit — caller commits atomically with quote acceptance.
    """
    existing = db.scalar(
        select(Order).where(Order.accepted_quotation_id == quote.id)
    )
    if existing is not None:
        return existing

    existing_by_req = db.scalar(
        select(Order).where(Order.quotation_request_id == req_obj.id)
    )
    if existing_by_req is not None:
        return existing_by_req

    if not bypass_capacity_check:
        lock_vendor_for_capacity(db, req_obj.vendor_profile_id)
        capacity = evaluate_writer_capacity(
            db,
            req_obj.vendor_profile_id,
            proposed_deadline_at=req_obj.deadline_at,
            proposed_complexity=req_obj.complexity_level,
        )
        if not capacity.can_accept_order:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"{capacity.rejection_reason_code}: {capacity.rejection_reason} "
                    f"(active={capacity.active_order_count}/{capacity.max_capacity})"
                ),
            )

    now = datetime.now(UTC)
    initial_status = (
        OrderStatus.AWAITING_MATERIAL.value
        if req_obj.work_mode == "HANDWRITTEN"
        else OrderStatus.CONFIRMED.value
    )
    order = Order(
        order_number=_build_unique_order_number(db),
        quotation_request_id=req_obj.id,
        accepted_quotation_id=quote.id,
        client_user_id=req_obj.client_user_id,
        vendor_profile_id=req_obj.vendor_profile_id,
        service_category_id=req_obj.service_category_id,
        title=req_obj.title,
        subject=req_obj.subject,
        work_mode=req_obj.work_mode,
        requirements_snapshot=build_requirements_snapshot(req_obj),
        pricing_snapshot=dict(quote.pricing_snapshot or {}),
        currency=quote.currency,
        agreed_amount=quote.client_total_payable,
        platform_commission_amount=quote.platform_commission_amount,
        writer_expected_earnings=quote.writer_expected_earnings,
        status=initial_status,
        progress_percentage=0,
        service_address=req_obj.service_address,
        service_area_id=req_obj.service_area_id,
        service_city=req_obj.service_city,
        service_state=req_obj.service_state,
        service_pin_code=req_obj.service_pin_code,
        service_landmark=req_obj.service_landmark,
        service_latitude=req_obj.service_latitude,
        service_longitude=req_obj.service_longitude,
        agreed_deadline_at=ensure_utc(req_obj.deadline_at),
        conversation_reference_id=uuid.uuid4(),
        conversation_channels=[
            "CLIENT_VENDOR_ADMIN_GROUP",
            "ADMIN_CLIENT",
            "ADMIN_VENDOR",
        ],
        created_at=now,
        updated_at=now,
    )

    try:
        with db.begin_nested():
            db.add(order)
            db.flush()

            db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    actor_user_id=actor_user_id,
                    actor_role="CLIENT",
                    previous_status="NONE",
                    new_status=initial_status,
                    reason=(
                        "Order automatically created from accepted quotation "
                        f"(v{quote.version_number})."
                    ),
                    created_at=now,
                )
            )
            db.add(
                OrderLogistics(
                    order_id=order.id,
                    status=LogisticsStatus.NOT_REQUIRED.value,
                    created_at=now,
                    updated_at=now,
                )
            )
            db.flush()
    except IntegrityError:
        # Handle concurrent race where another transaction created the order first.
        raced = db.scalar(
            select(Order).where(Order.accepted_quotation_id == quote.id)
        )
        if raced is not None:
            return raced
        raise

    return order


def transition_order_status(
    db: Session,
    *,
    order: Order,
    new_status: str,
    actor_user_id: uuid.UUID,
    actor_role: str,
    reason: str | None = None,
) -> Order:
    """Validate and execute a state transition, recording immutable history."""
    if new_status == order.status:
        return order

    allowed_for_role = ALLOWED_TRANSITIONS.get(actor_role, {})
    allowed_targets = allowed_for_role.get(order.status, frozenset())
    if new_status not in allowed_targets:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Transition from {order.status} to {new_status} is not permitted "
                f"for role {actor_role}."
            ),
        )

    now = datetime.now(UTC)
    prev_status = order.status
    order.status = new_status
    order.updated_at = now

    if new_status == OrderStatus.IN_PROGRESS.value and order.started_at is None:
        order.started_at = now
    elif new_status == OrderStatus.SUBMITTED.value:
        order.submitted_at = now
        if order.progress_percentage < 100:
            order.progress_percentage = 100
    elif new_status == OrderStatus.COMPLETED.value:
        order.completed_at = now
        order.progress_percentage = 100
        # Phase 9: Recognize platform commission & writer payable atomically on completion.
        post_order_completed_entry(db, order=order, actor_user_id=actor_user_id)
    elif new_status == OrderStatus.CANCELLED.value:
        order.cancelled_at = now

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            previous_status=prev_status,
            new_status=new_status,
            reason=reason,
            created_at=now,
        )
    )
    return order


def sync_order_status_from_logistics(
    db: Session,
    *,
    order: Order,
    logistics_status: str,
    actor_user_id: uuid.UUID,
    notes: str | None = None,
) -> None:
    """Synchronize non-terminal order statuses with physical logistics milestones."""
    if order.status in TERMINAL_ORDER_STATUSES or order.status == OrderStatus.DISPUTED.value:
        return

    mapping = {
        LogisticsStatus.SCHEDULED.value: OrderStatus.MATERIAL_PICKUP_SCHEDULED.value,
        LogisticsStatus.PICKED_UP.value: OrderStatus.MATERIAL_IN_TRANSIT.value,
        LogisticsStatus.IN_TRANSIT.value: OrderStatus.MATERIAL_IN_TRANSIT.value,
        LogisticsStatus.RECEIVED_BY_WRITER.value: OrderStatus.MATERIAL_RECEIVED.value,
    }
    target = mapping.get(logistics_status)
    if target is None or target == order.status:
        return

    prev = order.status
    now = datetime.now(UTC)
    order.status = target
    order.updated_at = now
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            actor_user_id=actor_user_id,
            actor_role="ADMIN",
            previous_status=prev,
            new_status=target,
            reason=notes or f"Logistics status updated to {logistics_status}.",
            created_at=now,
        )
    )


def load_order_with_relations(
    db: Session, order_id: uuid.UUID, *, lock: bool = False
) -> Order | None:
    """Load an Order with all related collections eagerly."""
    stmt = (
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.status_history),
            selectinload(Order.milestones),
            selectinload(Order.deadline_changes),
            selectinload(Order.cancellation_requests),
            selectinload(Order.disputes),
            selectinload(Order.logistics).selectinload(OrderLogistics.history),
            selectinload(Order.internal_notes),
        )
    )
    if lock and db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def _resolve_display_names(
    db: Session, order: Order
) -> tuple[str | None, str | None, str | None]:
    service_name = db.scalar(
        select(ServiceCategory.name).where(ServiceCategory.id == order.service_category_id)
    )
    client_display_name = db.scalar(
        select(ClientProfile.display_name).where(ClientProfile.user_id == order.client_user_id)
    )
    vendor_display_name = db.scalar(
        select(VendorProfile.display_name).where(VendorProfile.id == order.vendor_profile_id)
    )
    return service_name, client_display_name, vendor_display_name


def _serialize_logistics_history(
    items: list[OrderLogisticsHistory],
) -> list[OrderLogisticsHistoryResponse]:
    return [OrderLogisticsHistoryResponse.model_validate(item) for item in items]


def _serialize_logistics_client(
    logistics: OrderLogistics | None,
) -> OrderLogisticsClientResponse | None:
    if logistics is None:
        return None
    return OrderLogisticsClientResponse(
        id=logistics.id,
        status=logistics.status,
        pickup_address=logistics.pickup_address,
        pickup_contact_name=logistics.pickup_contact_name,
        pickup_contact_phone=logistics.pickup_contact_phone,
        preferred_pickup_window=logistics.preferred_pickup_window,
        material_description=logistics.material_description,
        special_instructions=logistics.special_instructions,
        assigned_handler_name=logistics.assigned_handler_name,
        assigned_handler_contact=logistics.assigned_handler_contact,
        pickup_proof_ref=logistics.pickup_proof_ref,
        delivery_proof_ref=logistics.delivery_proof_ref,
        picked_up_at=logistics.picked_up_at,
        received_by_writer_at=logistics.received_by_writer_at,
        delivered_at=logistics.delivered_at,
        updated_at=logistics.updated_at,
        history=_serialize_logistics_history(logistics.history),
    )


def _serialize_logistics_vendor(
    logistics: OrderLogistics | None,
) -> OrderLogisticsVendorResponse | None:
    if logistics is None:
        return None
    # Protect client PII: only expose address/contact when physical handling is active.
    expose_contact = logistics.status in VENDOR_VISIBLE_LOGISTICS_STATUSES
    return OrderLogisticsVendorResponse(
        id=logistics.id,
        status=logistics.status,
        pickup_address=logistics.pickup_address if expose_contact else None,
        pickup_contact_name=logistics.pickup_contact_name if expose_contact else None,
        pickup_contact_phone=logistics.pickup_contact_phone if expose_contact else None,
        preferred_pickup_window=logistics.preferred_pickup_window,
        material_description=logistics.material_description,
        special_instructions=logistics.special_instructions,
        assigned_handler_name=logistics.assigned_handler_name,
        pickup_proof_ref=logistics.pickup_proof_ref,
        delivery_proof_ref=logistics.delivery_proof_ref,
        picked_up_at=logistics.picked_up_at,
        received_by_writer_at=logistics.received_by_writer_at,
        delivered_at=logistics.delivered_at,
        updated_at=logistics.updated_at,
        history=_serialize_logistics_history(logistics.history),
    )


def _serialize_logistics_admin(
    logistics: OrderLogistics | None,
) -> OrderLogisticsAdminResponse | None:
    client_view = _serialize_logistics_client(logistics)
    if client_view is None:
        return None
    return OrderLogisticsAdminResponse(**client_view.model_dump())


def _base_summary_kwargs(db: Session, order: Order) -> dict[str, Any]:
    service_name, client_display_name, vendor_display_name = _resolve_display_names(db, order)
    logistics_status = order.logistics.status if order.logistics is not None else None
    return {
        "id": order.id,
        "order_number": order.order_number,
        "quotation_request_id": order.quotation_request_id,
        "accepted_quotation_id": order.accepted_quotation_id,
        "client_user_id": order.client_user_id,
        "vendor_profile_id": order.vendor_profile_id,
        "service_category_id": order.service_category_id,
        "service_name": service_name,
        "client_display_name": client_display_name,
        "vendor_display_name": vendor_display_name,
        "title": order.title,
        "subject": order.subject,
        "work_mode": order.work_mode,
        "currency": order.currency,
        "agreed_amount": order.agreed_amount,
        "status": order.status,
        "payment_status": order.payment_status,
        "service_city": order.service_city,
        "service_pin_code": order.service_pin_code,
        "progress_percentage": order.progress_percentage,
        "agreed_deadline_at": order.agreed_deadline_at,
        "is_overdue": is_order_overdue(order),
        "logistics_status": logistics_status,
        "conversation_reference_id": order.conversation_reference_id,
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }


def serialize_order_summary_for_client(db: Session, order: Order) -> OrderSummaryBase:
    return OrderSummaryBase(**_base_summary_kwargs(db, order))


def serialize_order_summary_for_vendor(db: Session, order: Order) -> OrderVendorSummaryResponse:
    return OrderVendorSummaryResponse(
        **_base_summary_kwargs(db, order),
        writer_expected_earnings=order.writer_expected_earnings,
        platform_commission_amount=order.platform_commission_amount,
    )


def serialize_order_summary_for_admin(db: Session, order: Order) -> OrderAdminSummaryResponse:
    return OrderAdminSummaryResponse(
        **_base_summary_kwargs(db, order),
        platform_commission_amount=order.platform_commission_amount,
        writer_expected_earnings=order.writer_expected_earnings,
    )


def _common_detail_kwargs(db: Session, order: Order) -> dict[str, Any]:
    return {
        **_base_summary_kwargs(db, order),
        "requirements_snapshot": order.requirements_snapshot,
        "pricing_snapshot": order.pricing_snapshot,
        "started_at": order.started_at,
        "submitted_at": order.submitted_at,
        "completed_at": order.completed_at,
        "cancelled_at": order.cancelled_at,
        "conversation_channels": order.conversation_channels,
        "status_history": [
            OrderStatusHistoryResponse.model_validate(h) for h in order.status_history
        ],
        "milestones": [OrderMilestoneResponse.model_validate(m) for m in order.milestones],
        "deadline_changes": [
            OrderDeadlineChangeResponse.model_validate(d) for d in order.deadline_changes
        ],
        "cancellation_requests": [
            OrderCancellationRequestResponse.model_validate(c)
            for c in order.cancellation_requests
        ],
    }


def _serialize_dispute_public(dispute: OrderDispute) -> OrderDisputePublicResponse:
    return OrderDisputePublicResponse(
        id=dispute.id,
        opened_by_user_id=dispute.opened_by_user_id,
        opened_by_role=dispute.opened_by_role,
        reason=dispute.reason,
        description=dispute.description,
        status=dispute.status,
        resolution_summary=dispute.resolution_summary,
        resolved_at=dispute.resolved_at,
        created_at=dispute.created_at,
    )


def _serialize_dispute_admin(dispute: OrderDispute) -> OrderDisputeAdminResponse:
    return OrderDisputeAdminResponse(
        id=dispute.id,
        opened_by_user_id=dispute.opened_by_user_id,
        opened_by_role=dispute.opened_by_role,
        reason=dispute.reason,
        description=dispute.description,
        status=dispute.status,
        resolution_summary=dispute.resolution_summary,
        admin_notes=dispute.admin_notes,
        resolved_by_user_id=dispute.resolved_by_user_id,
        resolved_at=dispute.resolved_at,
        created_at=dispute.created_at,
    )


def serialize_order_for_client(db: Session, order: Order) -> ClientOrderResponse:
    return ClientOrderResponse(
        **_common_detail_kwargs(db, order),
        disputes=[_serialize_dispute_public(d) for d in order.disputes],
        logistics=_serialize_logistics_client(order.logistics),
    )


def serialize_order_for_vendor(db: Session, order: Order) -> VendorOrderResponse:
    return VendorOrderResponse(
        **_common_detail_kwargs(db, order),
        platform_commission_amount=order.platform_commission_amount,
        writer_expected_earnings=order.writer_expected_earnings,
        disputes=[_serialize_dispute_public(d) for d in order.disputes],
        logistics=_serialize_logistics_vendor(order.logistics),
    )


def serialize_order_for_admin(db: Session, order: Order) -> AdminOrderResponse:
    return AdminOrderResponse(
        **_common_detail_kwargs(db, order),
        platform_commission_amount=order.platform_commission_amount,
        writer_expected_earnings=order.writer_expected_earnings,
        disputes=[_serialize_dispute_admin(d) for d in order.disputes],
        logistics=_serialize_logistics_admin(order.logistics),
        internal_notes=[
            OrderInternalNoteResponse.model_validate(n) for n in order.internal_notes
        ],
    )


__all__ = [
    "ALLOWED_TRANSITIONS",
    "TERMINAL_ORDER_STATUSES",
    "VENDOR_VISIBLE_LOGISTICS_STATUSES",
    "OrderCancellationRequest",
    "OrderDeadlineChange",
    "OrderInternalNote",
    "OrderMilestone",
    "build_requirements_snapshot",
    "create_order_from_accepted_quotation",
    "ensure_utc",
    "generate_order_number",
    "is_order_overdue",
    "load_order_with_relations",
    "serialize_order_for_admin",
    "serialize_order_for_client",
    "serialize_order_for_vendor",
    "serialize_order_summary_for_admin",
    "serialize_order_summary_for_client",
    "serialize_order_summary_for_vendor",
    "sync_order_status_from_logistics",
    "transition_order_status",
]
