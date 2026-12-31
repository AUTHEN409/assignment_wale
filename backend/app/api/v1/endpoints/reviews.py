"""Phase 14 Verified Order Reviews & Ratings API endpoints.

Security guarantees:
- Only the owning CLIENT of a COMPLETED order can create a review (one per order via UNIQUE).
- Only the original CLIENT can edit via PATCH within 7 days of creation.
- Vendor reply restricted to the reviewed vendor (single reply).
- Admin hide/restore requires a reason and records a Phase 12 AdminAuditEvent.
- Public review endpoints exclude hidden reviews and expose zero client PII.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_client_ip, require_roles, verify_csrf_token
from app.api.v1.endpoints.admin_ops import record_admin_audit
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.auth import RoleName, User
from app.models.order import Order, OrderStatus
from app.models.profile import VendorProfile, VendorProfileStatus
from app.models.review import OrderReview
from app.schemas.review import (
    AdminReviewModerateRequest,
    OrderReviewCreateRequest,
    OrderReviewDetailResponse,
    OrderReviewUpdateRequest,
    PublicOrderReviewItem,
    PublicWriterReviewsPage,
    VendorReviewReplyRequest,
)
from app.services.reviews import (
    anonymize_reviewer_name,
    get_bulk_writer_ratings,
    is_review_editable,
    review_edit_window_ends_at,
)

router = APIRouter(tags=["Reviews & Ratings"])

ClientAuth = Annotated[AuthContext, Depends(require_roles(RoleName.CLIENT.value))]
VendorAuth = Annotated[AuthContext, Depends(require_roles(RoleName.VENDOR.value))]
AdminAuth = Annotated[AuthContext, Depends(require_roles(RoleName.ADMIN.value))]
AnyAuth = Annotated[
    AuthContext,
    Depends(require_roles(RoleName.CLIENT.value, RoleName.VENDOR.value, RoleName.ADMIN.value)),
]
DbSession = Annotated[Session, Depends(get_db)]


def _serialize_detail(
    review: OrderReview, *, viewer_user_id: uuid.UUID
) -> OrderReviewDetailResponse:
    return OrderReviewDetailResponse(
        id=review.id,
        order_id=review.order_id,
        vendor_profile_id=review.vendor_profile_id,
        rating=review.rating,
        comment=review.comment,
        vendor_reply=review.vendor_reply,
        vendor_replied_at=review.vendor_replied_at,
        is_hidden=review.is_hidden,
        moderation_reason=(
            review.moderation_reason
            if viewer_user_id != review.client_user_id or review.is_hidden
            else None
        ),
        can_edit=(
            viewer_user_id == review.client_user_id and is_review_editable(review.created_at)
        ),
        edit_window_ends_at=review_edit_window_ends_at(review.created_at),
        created_at=review.created_at,
        updated_at=review.updated_at,
    )


@router.get(
    "/orders/{order_id}/review",
    response_model=OrderReviewDetailResponse | None,
    summary="Get the review for an authorized order (if submitted)",
)
def get_order_review(
    order_id: uuid.UUID,
    ctx: AnyAuth,
    db: DbSession,
) -> OrderReviewDetailResponse | None:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    is_admin = RoleName.ADMIN.value in ctx.roles
    is_client = order.client_user_id == ctx.user.id
    is_vendor = False
    if not is_admin and not is_client:
        vp = db.scalar(select(VendorProfile).where(VendorProfile.user_id == ctx.user.id))
        is_vendor = vp is not None and vp.id == order.vendor_profile_id
    if not (is_admin or is_client or is_vendor):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    review = db.scalar(select(OrderReview).where(OrderReview.order_id == order.id))
    if review is None:
        return None
    return _serialize_detail(review, viewer_user_id=ctx.user.id)


@router.post(
    "/orders/{order_id}/review",
    response_model=OrderReviewDetailResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Submit a verified review for a completed order (one per order)",
)
def create_order_review(
    order_id: uuid.UUID,
    payload: OrderReviewCreateRequest,
    request: Request,
    ctx: ClientAuth,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> OrderReviewDetailResponse:
    rate_limiter.check(
        f"review_write:user:{ctx.user.id}",
        limit=20,
        window_seconds=60,
    )
    order = db.get(Order, order_id)
    if order is None or order.client_user_id != ctx.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status != OrderStatus.COMPLETED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only COMPLETED orders can be reviewed.",
        )

    existing = db.scalar(select(OrderReview).where(OrderReview.order_id == order.id))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A review already exists for this order. Use PATCH to edit within 7 days.",
        )

    review = OrderReview(
        order_id=order.id,
        client_user_id=ctx.user.id,
        vendor_profile_id=order.vendor_profile_id,
        rating=payload.rating,
        comment=payload.comment.strip() if payload.comment and payload.comment.strip() else None,
        is_hidden=False,
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A review already exists for this order.",
        ) from exc
    db.refresh(review)
    _ = get_client_ip(request), settings
    return _serialize_detail(review, viewer_user_id=ctx.user.id)


@router.patch(
    "/orders/{order_id}/review",
    response_model=OrderReviewDetailResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Edit an existing review within the 7-day editing window (original client only)",
)
def update_order_review(
    order_id: uuid.UUID,
    payload: OrderReviewUpdateRequest,
    ctx: ClientAuth,
    db: DbSession,
) -> OrderReviewDetailResponse:
    rate_limiter.check(f"review_write:user:{ctx.user.id}", limit=20, window_seconds=60)
    review = db.scalar(select(OrderReview).where(OrderReview.order_id == order_id))
    if review is None or review.client_user_id != ctx.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")

    if not is_review_editable(review.created_at):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Review editing window (7 days from creation) has expired.",
        )

    if payload.rating is None and "comment" not in payload.model_fields_set:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide rating and/or comment to update.",
        )

    if payload.rating is not None:
        review.rating = payload.rating
    if "comment" in payload.model_fields_set:
        review.comment = (
            payload.comment.strip() if payload.comment and payload.comment.strip() else None
        )
    review.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(review)
    return _serialize_detail(review, viewer_user_id=ctx.user.id)


@router.get(
    "/writers/{vendor_id}/reviews",
    response_model=PublicWriterReviewsPage,
    summary="Public paginated reviews for a discoverable writer (hidden reviews excluded)",
)
def list_public_writer_reviews(
    vendor_id: uuid.UUID,
    request: Request,
    db: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
) -> PublicWriterReviewsPage:
    rate_limiter.check(
        f"writers_discovery:ip:{get_client_ip(request)}",
        limit=settings.rate_limit_public_discovery_max,
        window_seconds=settings.rate_limit_public_discovery_window_seconds,
    )
    vp = db.scalar(
        select(VendorProfile).where(
            VendorProfile.id == vendor_id,
            VendorProfile.is_publicly_visible.is_(True),
            VendorProfile.status != VendorProfileStatus.SUSPENDED.value,
        )
    )
    if vp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Writer not found.")

    ratings_map = get_bulk_writer_ratings(db, [vp.id])
    avg_rating, review_count = ratings_map.get(vp.id, (None, 0))

    total = int(
        db.scalar(
            select(func.count(OrderReview.id)).where(
                OrderReview.vendor_profile_id == vp.id,
                OrderReview.is_hidden.is_(False),
            )
        )
        or 0
    )
    rows = list(
        db.execute(
            select(OrderReview, User.full_name)
            .join(User, User.id == OrderReview.client_user_id)
            .where(
                OrderReview.vendor_profile_id == vp.id,
                OrderReview.is_hidden.is_(False),
            )
            .order_by(OrderReview.created_at.desc(), OrderReview.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    items = [
        PublicOrderReviewItem(
            id=rev.id,
            reviewer_label=anonymize_reviewer_name(full_name),
            rating=rev.rating,
            comment=rev.comment,
            vendor_reply=rev.vendor_reply,
            vendor_replied_at=rev.vendor_replied_at,
            created_at=rev.created_at,
            updated_at=rev.updated_at,
        )
        for rev, full_name in rows
    ]
    return PublicWriterReviewsPage(
        vendor_id=vp.id,
        average_rating=avg_rating,
        review_count=review_count,
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/vendor/reviews/{review_id}/reply",
    response_model=OrderReviewDetailResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Post a single public reply to a received review (reviewed vendor only)",
)
def reply_to_vendor_review(
    review_id: uuid.UUID,
    payload: VendorReviewReplyRequest,
    ctx: VendorAuth,
    db: DbSession,
) -> OrderReviewDetailResponse:
    vp = db.scalar(select(VendorProfile).where(VendorProfile.user_id == ctx.user.id))
    if vp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vendor profile not found."
        )
    review = db.get(OrderReview, review_id)
    if review is None or review.vendor_profile_id != vp.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    if review.vendor_reply is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A reply has already been posted for this review.",
        )
    review.vendor_reply = payload.reply.strip()
    review.vendor_replied_at = datetime.now(UTC)
    db.commit()
    db.refresh(review)
    return _serialize_detail(review, viewer_user_id=ctx.user.id)


@router.get(
    "/admin/reviews",
    response_model=list[OrderReviewDetailResponse],
    summary="List reviews for administrative moderation",
)
def list_admin_reviews(
    ctx: AdminAuth,
    db: DbSession,
    hidden_only: bool = Query(default=False),
) -> list[OrderReviewDetailResponse]:
    stmt = select(OrderReview).order_by(OrderReview.created_at.desc()).limit(200)
    if hidden_only:
        stmt = stmt.where(OrderReview.is_hidden.is_(True))
    rows = list(db.scalars(stmt))
    return [_serialize_detail(r, viewer_user_id=ctx.user.id) for r in rows]


@router.post(
    "/admin/reviews/{review_id}/moderate",
    response_model=OrderReviewDetailResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Hide or restore a review with mandatory reason and AdminAuditEvent",
)
def moderate_admin_review(
    review_id: uuid.UUID,
    payload: AdminReviewModerateRequest,
    ctx: AdminAuth,
    db: DbSession,
) -> OrderReviewDetailResponse:
    review = db.get(OrderReview, review_id)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")

    previous_hidden = review.is_hidden
    review.is_hidden = payload.is_hidden
    review.moderation_reason = payload.reason.strip()
    review.moderated_by_user_id = ctx.user.id
    review.moderated_at = datetime.now(UTC)

    record_admin_audit(
        db,
        actor_user_id=ctx.user.id,
        action="REVIEW_HIDDEN" if payload.is_hidden else "REVIEW_RESTORED",
        entity_type="ORDER_REVIEW",
        entity_id=str(review.id),
        outcome="SUCCESS",
        reason=payload.reason.strip(),
        metadata_json={
            "order_id": str(review.order_id),
            "vendor_profile_id": str(review.vendor_profile_id),
            "previous_is_hidden": previous_hidden,
            "new_is_hidden": payload.is_hidden,
        },
    )
    db.commit()
    db.refresh(review)
    return _serialize_detail(review, viewer_user_id=ctx.user.id)
