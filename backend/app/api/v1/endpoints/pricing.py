"""Public pricing discovery, server-side estimation, and vendor pricing management APIs."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import AuthContext, get_client_ip, require_roles, verify_csrf_token
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.auth import RoleName
from app.models.pricing import (
    PolicyScope,
    ServiceCategory,
    VendorServicePricing,
    WorkMode,
)
from app.models.profile import VendorProfile, VendorProfileStatus
from app.schemas.pricing import (
    PriceEstimateRequest,
    PriceEstimateResponse,
    ServiceCategoryResponse,
    VendorServicePricingCreate,
    VendorServicePricingResponse,
    VendorServicePricingUpdate,
)
from app.services.pricing import (
    ensure_default_service_categories,
    get_or_create_policy,
    serialize_vendor_pricing,
    validate_surcharge_map,
)
from app.services.pricing_engine import estimate_from_vendor_pricing
from app.services.profiles import ensure_vendor_not_suspended, get_vendor_profile_or_404

router = APIRouter(tags=["Pricing"])

VendorAuth = Annotated[AuthContext, Depends(require_roles(RoleName.VENDOR.value))]


@router.get(
    "/pricing/services",
    response_model=list[ServiceCategoryResponse],
    summary="List active approved academic service categories",
)
def list_public_services(
    db: Annotated[Session, Depends(get_db)],
) -> list[ServiceCategoryResponse]:
    ensure_default_service_categories(db)
    rows = db.scalars(
        select(ServiceCategory)
        .where(ServiceCategory.is_active.is_(True))
        .order_by(ServiceCategory.name.asc())
    ).all()
    return [ServiceCategoryResponse.model_validate(r, from_attributes=True) for r in rows]


@router.get(
    "/pricing/vendors/{vendor_id}",
    response_model=list[VendorServicePricingResponse],
    summary="List active pricing configurations for a publicly visible writer",
)
def list_public_vendor_pricing(
    vendor_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
) -> list[VendorServicePricingResponse]:
    vendor = db.scalar(
        select(VendorProfile).where(
            VendorProfile.id == vendor_id,
            VendorProfile.is_publicly_visible.is_(True),
            VendorProfile.status != VendorProfileStatus.SUSPENDED.value,
        )
    )
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Writer not found.")

    rows = db.scalars(
        select(VendorServicePricing)
        .options(selectinload(VendorServicePricing.service_category))
        .where(
            VendorServicePricing.vendor_profile_id == vendor.id,
            VendorServicePricing.is_active.is_(True),
        )
    ).all()
    return [serialize_vendor_pricing(r) for r in rows]


@router.post(
    "/pricing/estimate",
    response_model=PriceEstimateResponse,
    summary="Calculate server-side Decimal price estimate (never trusts frontend prices)",
)
def calculate_estimate(
    payload: PriceEstimateRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> PriceEstimateResponse:
    rate_limiter.check(
        f"pricing_estimate:ip:{get_client_ip(request)}",
        limit=settings.rate_limit_pricing_estimate_max,
        window_seconds=settings.rate_limit_pricing_estimate_window_seconds,
    )
    vendor = db.scalar(
        select(VendorProfile).where(
            VendorProfile.id == payload.vendor_id,
            VendorProfile.is_publicly_visible.is_(True),
            VendorProfile.status != VendorProfileStatus.SUSPENDED.value,
        )
    )
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Writer not found.")

    pricing = db.scalar(
        select(VendorServicePricing).where(
            VendorServicePricing.vendor_profile_id == vendor.id,
            VendorServicePricing.service_category_id == payload.service_category_id,
            VendorServicePricing.is_active.is_(True),
            or_(
                VendorServicePricing.work_mode == payload.work_mode,
                VendorServicePricing.work_mode == WorkMode.BOTH.value,
            ),
        )
    )
    if pricing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active pricing configuration found for this writer and service.",
        )

    policy = get_or_create_policy(db, PolicyScope.WRITER_QUOTATION.value)
    breakdown = estimate_from_vendor_pricing(
        policy=policy,
        vendor_pricing=pricing,
        page_count=payload.page_count,
        word_count=payload.word_count,
        estimated_hours=payload.estimated_hours,
        complexity_level=payload.complexity_level,
        deadline_at=payload.deadline_at,
    )
    return PriceEstimateResponse(**breakdown.__dict__)


# ---------------------------------------------------------------------------
# Vendor Pricing CRUD
# ---------------------------------------------------------------------------
@router.get(
    "/vendor/pricing",
    response_model=list[VendorServicePricingResponse],
    summary="List authenticated vendor's pricing configurations",
)
def list_my_pricing(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[VendorServicePricingResponse]:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    rows = db.scalars(
        select(VendorServicePricing)
        .options(selectinload(VendorServicePricing.service_category))
        .where(VendorServicePricing.vendor_profile_id == profile.id)
        .order_by(VendorServicePricing.created_at.desc())
    ).all()
    return [serialize_vendor_pricing(r) for r in rows]


@router.post(
    "/vendor/pricing",
    response_model=VendorServicePricingResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
    summary="Create vendor service pricing configuration",
)
def create_my_pricing(
    payload: VendorServicePricingCreate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorServicePricingResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    ensure_default_service_categories(db)
    policy = get_or_create_policy(db, PolicyScope.WRITER_QUOTATION.value)

    category = db.get(ServiceCategory, payload.service_category_id)
    if category is None or not category.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Service category not found or inactive."
        )
    if payload.pricing_model not in set(policy.enabled_pricing_models or []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Pricing model '{payload.pricing_model}' is disabled by platform policy.",
        )
    if (
        category.allowed_pricing_models
        and payload.pricing_model not in category.allowed_pricing_models
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Pricing model '{payload.pricing_model}' is not allowed for {category.name}.",
        )

    existing = db.scalar(
        select(VendorServicePricing).where(
            VendorServicePricing.vendor_profile_id == profile.id,
            VendorServicePricing.service_category_id == payload.service_category_id,
            VendorServicePricing.work_mode == payload.work_mode,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pricing for this service and work mode already exists.",
        )

    comp = validate_surcharge_map(
        payload.complexity_surcharges,
        max_pct=policy.max_complexity_surcharge_pct,
        field_name="Complexity surcharge",
    )
    urg = validate_surcharge_map(
        payload.urgency_surcharges,
        max_pct=policy.max_urgency_surcharge_pct,
        field_name="Urgency surcharge",
    )

    row = VendorServicePricing(
        vendor_profile_id=profile.id,
        service_category_id=payload.service_category_id,
        subject=payload.subject.strip() if payload.subject else None,
        work_mode=payload.work_mode,
        pricing_model=payload.pricing_model,
        currency=policy.currency,
        base_price=payload.base_price,
        rate_per_unit=payload.rate_per_unit,
        minimum_order_amount=payload.minimum_order_amount,
        complexity_surcharges=comp,
        urgency_surcharges=urg,
        custom_pricing_notes=payload.custom_pricing_notes,
        is_active=payload.is_active,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    row = db.scalar(
        select(VendorServicePricing)
        .options(selectinload(VendorServicePricing.service_category))
        .where(VendorServicePricing.id == row.id)
    )
    assert row is not None
    return serialize_vendor_pricing(row)


@router.patch(
    "/vendor/pricing/{pricing_id}",
    response_model=VendorServicePricingResponse,
    dependencies=[Depends(verify_csrf_token)],
    summary="Update vendor pricing without affecting historical quotations",
)
def update_my_pricing(
    pricing_id: uuid.UUID,
    payload: VendorServicePricingUpdate,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> VendorServicePricingResponse:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    row = db.scalar(
        select(VendorServicePricing)
        .options(selectinload(VendorServicePricing.service_category))
        .where(
            VendorServicePricing.id == pricing_id,
            VendorServicePricing.vendor_profile_id == profile.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pricing not found.")

    policy = get_or_create_policy(db, PolicyScope.WRITER_QUOTATION.value)
    updates = payload.model_dump(exclude_unset=True)
    if "pricing_model" in updates and updates["pricing_model"] is not None:
        if updates["pricing_model"] not in set(policy.enabled_pricing_models or []):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Pricing model is disabled by platform policy.",
            )
    if "complexity_surcharges" in updates and updates["complexity_surcharges"] is not None:
        updates["complexity_surcharges"] = validate_surcharge_map(
            updates["complexity_surcharges"],
            max_pct=policy.max_complexity_surcharge_pct,
            field_name="Complexity surcharge",
        )
    if "urgency_surcharges" in updates and updates["urgency_surcharges"] is not None:
        updates["urgency_surcharges"] = validate_surcharge_map(
            updates["urgency_surcharges"],
            max_pct=policy.max_urgency_surcharge_pct,
            field_name="Urgency surcharge",
        )

    for field, value in updates.items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return serialize_vendor_pricing(row)


@router.delete(
    "/vendor/pricing/{pricing_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_token)],
    summary="Disable/remove vendor pricing configuration",
)
def delete_my_pricing(
    pricing_id: uuid.UUID,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    profile = get_vendor_profile_or_404(db, ctx.user.id)
    ensure_vendor_not_suspended(profile)
    row = db.get(VendorServicePricing, pricing_id)
    if row is None or row.vendor_profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pricing not found.")
    db.delete(row)
    db.commit()
