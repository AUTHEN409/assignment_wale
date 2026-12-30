"""Admin-only pricing policy, service category, quotation stats, and audit endpoints."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, require_roles, verify_csrf_token
from app.db.session import get_db
from app.models.auth import RoleName
from app.models.pricing import (
    PolicyScope,
    PricingAuditLog,
    Quotation,
    QuotationRequest,
    QuotationRequestStatus,
    QuotationStatus,
    ServiceCategory,
)
from app.schemas.pricing import (
    AdminQuotationStatsResponse,
    PaginatedAdminQuotationsResponse,
    PlatformPolicyResponse,
    PlatformPolicyUpdate,
    PolicyScopeLiteral,
    PricingAuditLogResponse,
    QuotationRequestResponse,
    ServiceCategoryCreate,
    ServiceCategoryResponse,
    ServiceCategoryUpdate,
)
from app.services.pricing import (
    ensure_default_service_categories,
    get_or_create_policy,
    record_pricing_audit,
    serialize_quotation_request,
)

router = APIRouter(prefix="/admin", tags=["Admin Pricing"])

AdminAuth = Annotated[AuthContext, Depends(require_roles(RoleName.ADMIN.value))]


@router.get("/pricing/policies/{policy_scope}", response_model=PlatformPolicyResponse)
def get_policy(
    policy_scope: PolicyScopeLiteral,
    _ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> PlatformPolicyResponse:
    policy = get_or_create_policy(db, policy_scope)
    return PlatformPolicyResponse.model_validate(policy, from_attributes=True)


@router.put(
    "/pricing/policies/{policy_scope}",
    response_model=PlatformPolicyResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def update_policy(
    policy_scope: PolicyScopeLiteral,
    payload: PlatformPolicyUpdate,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> PlatformPolicyResponse:
    if payload.max_price < payload.min_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="max_price must be greater than or equal to min_price.",
        )

    policy = get_or_create_policy(db, policy_scope)
    previous = {
        "currency": policy.currency,
        "min_price": str(policy.min_price),
        "max_price": str(policy.max_price),
        "commission_rate_pct": str(policy.commission_rate_pct),
        "max_urgency_surcharge_pct": str(policy.max_urgency_surcharge_pct),
        "max_complexity_surcharge_pct": str(policy.max_complexity_surcharge_pct),
        "max_discount_pct": str(policy.max_discount_pct),
        "enabled_pricing_models": list(policy.enabled_pricing_models or []),
    }

    policy.currency = payload.currency
    policy.min_price = payload.min_price
    policy.max_price = payload.max_price
    policy.commission_rate_pct = payload.commission_rate_pct
    policy.max_urgency_surcharge_pct = payload.max_urgency_surcharge_pct
    policy.max_complexity_surcharge_pct = payload.max_complexity_surcharge_pct
    policy.max_discount_pct = payload.max_discount_pct
    policy.enabled_pricing_models = list(payload.enabled_pricing_models)
    policy.default_quote_validity_hours = payload.default_quote_validity_hours
    policy.is_active = payload.is_active
    policy.updated_by_user_id = ctx.user.id

    record_pricing_audit(
        db,
        actor_user_id=ctx.user.id,
        entity_type="PlatformPricingPolicy",
        entity_id=str(policy.id),
        action="POLICY_UPDATED",
        previous_values=previous,
        new_values={
            "policy_scope": policy.policy_scope,
            "currency": policy.currency,
            "min_price": str(policy.min_price),
            "max_price": str(policy.max_price),
            "commission_rate_pct": str(policy.commission_rate_pct),
            "max_urgency_surcharge_pct": str(policy.max_urgency_surcharge_pct),
            "max_complexity_surcharge_pct": str(policy.max_complexity_surcharge_pct),
            "max_discount_pct": str(policy.max_discount_pct),
            "enabled_pricing_models": policy.enabled_pricing_models,
        },
        reason=payload.reason,
    )
    db.commit()
    db.refresh(policy)
    return PlatformPolicyResponse.model_validate(policy, from_attributes=True)


@router.get("/pricing/services", response_model=list[ServiceCategoryResponse])
def admin_list_services(
    _ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[ServiceCategoryResponse]:
    ensure_default_service_categories(db)
    rows = db.scalars(select(ServiceCategory).order_by(ServiceCategory.name.asc())).all()
    return [ServiceCategoryResponse.model_validate(r, from_attributes=True) for r in rows]


@router.post(
    "/pricing/services",
    response_model=ServiceCategoryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_create_service(
    payload: ServiceCategoryCreate,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ServiceCategoryResponse:
    exists = db.scalar(
        select(ServiceCategory).where(
            (ServiceCategory.slug == payload.slug) | (ServiceCategory.name == payload.name)
        )
    )
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Service category with this slug or name already exists.",
        )
    row = ServiceCategory(**payload.model_dump())
    db.add(row)
    db.flush()
    record_pricing_audit(
        db,
        actor_user_id=ctx.user.id,
        entity_type="ServiceCategory",
        entity_id=str(row.id),
        action="SERVICE_CREATED",
        new_values={"slug": row.slug, "name": row.name, "pricing_unit": row.pricing_unit},
    )
    db.commit()
    db.refresh(row)
    return ServiceCategoryResponse.model_validate(row, from_attributes=True)


@router.patch(
    "/pricing/services/{category_id}",
    response_model=ServiceCategoryResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_update_service(
    category_id: uuid.UUID,
    payload: ServiceCategoryUpdate,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ServiceCategoryResponse:
    row = db.get(ServiceCategory, category_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")
    updates = payload.model_dump(exclude_unset=True)
    previous = {k: getattr(row, k) for k in updates}
    for k, v in updates.items():
        setattr(row, k, v)
    record_pricing_audit(
        db,
        actor_user_id=ctx.user.id,
        entity_type="ServiceCategory",
        entity_id=str(row.id),
        action="SERVICE_UPDATED",
        previous_values=previous,
        new_values=updates,
    )
    db.commit()
    db.refresh(row)
    return ServiceCategoryResponse.model_validate(row, from_attributes=True)


@router.get("/pricing/audit-logs", response_model=list[PricingAuditLogResponse])
def admin_pricing_audit_logs(
    _ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[PricingAuditLogResponse]:
    rows = db.scalars(
        select(PricingAuditLog).order_by(PricingAuditLog.created_at.desc()).limit(limit)
    ).all()
    return [PricingAuditLogResponse.model_validate(r, from_attributes=True) for r in rows]


@router.get("/quotations", response_model=PaginatedAdminQuotationsResponse)
def admin_list_quotations(
    _ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedAdminQuotationsResponse:
    base_q = select(QuotationRequest).options(
        selectinload(QuotationRequest.service_category),
        selectinload(QuotationRequest.quotations),
        selectinload(QuotationRequest.status_history),
    )
    count_q = select(func.count(QuotationRequest.id))
    if status_filter:
        base_q = base_q.where(QuotationRequest.status == status_filter.upper())
        count_q = count_q.where(QuotationRequest.status == status_filter.upper())

    total = int(db.scalar(count_q) or 0)
    rows = db.scalars(
        base_q.order_by(QuotationRequest.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    policy = get_or_create_policy(db, PolicyScope.WRITER_QUOTATION.value)
    all_requests = db.scalars(select(QuotationRequest.status)).all()
    accepted_quotes = db.scalars(
        select(Quotation).where(Quotation.status == QuotationStatus.ACCEPTED.value)
    ).all()

    total_accepted_value = sum(
        (q.client_total_payable for q in accepted_quotes), start=Decimal("0.00")
    )
    total_commission = sum(
        (q.platform_commission_amount for q in accepted_quotes), start=Decimal("0.00")
    )

    stats = AdminQuotationStatsResponse(
        total_requests=len(all_requests),
        requested_count=sum(1 for s in all_requests if s == QuotationRequestStatus.REQUESTED.value),
        quoted_count=sum(1 for s in all_requests if s == QuotationRequestStatus.QUOTED.value),
        accepted_count=sum(1 for s in all_requests if s == QuotationRequestStatus.ACCEPTED.value),
        rejected_count=sum(1 for s in all_requests if s == QuotationRequestStatus.REJECTED.value),
        expired_count=sum(1 for s in all_requests if s == QuotationRequestStatus.EXPIRED.value),
        total_accepted_value=total_accepted_value,
        total_expected_commission=total_commission,
        currency=policy.currency,
    )

    return PaginatedAdminQuotationsResponse(
        items=[serialize_quotation_request(db, r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        stats=stats,
    )


@router.get("/quotations/{request_id}", response_model=QuotationRequestResponse)
def admin_get_quotation_detail(
    request_id: uuid.UUID,
    _ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> QuotationRequestResponse:
    row = db.scalar(
        select(QuotationRequest)
        .options(
            selectinload(QuotationRequest.service_category),
            selectinload(QuotationRequest.quotations),
            selectinload(QuotationRequest.status_history),
        )
        .where(QuotationRequest.id == request_id)
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Quotation request not found."
        )
    return serialize_quotation_request(db, row)
