"""Phase 8 (Revised) Indore-only Service Area & Nearby Writer Discovery APIs.

Privacy & Security:
- Never persists precise client GPS coordinates during nearby search.
- Never exposes exact writer home addresses publicly.
- Rate-limits nearby search requests.
- Hard capacity rules (max 3 active orders) always govern ranking ahead of distance.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    AuthContext,
    get_client_ip,
    get_current_auth_context,
    require_roles,
    verify_csrf_token,
)
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.location import LocationAuditEvent, ServiceArea
from app.models.order import Order
from app.models.profile import VendorProfile, VendorProfileStatus
from app.schemas.manual_payment import (
    LocationAuditEventResponse,
    ServiceAddressValidateRequest,
    ServiceAddressValidateResponse,
    ServiceAreaCreateRequest,
    ServiceAreaResponse,
    ServiceAreaUpdateRequest,
    WriterServiceLocationUpdateRequest,
)
from app.services.capacity import (
    MAX_ACTIVE_ORDERS,
    compute_availability_label,
    get_bulk_active_order_counts,
)
from app.services.location import (
    ensure_default_service_areas,
    haversine_km,
    is_within_active_service_area_boundary,
    parse_radii_km,
    validate_service_location,
)

router = APIRouter(tags=["locations-and-service-areas"])

AdminAuth = Annotated[AuthContext, Depends(require_roles("ADMIN"))]
VendorAuth = Annotated[AuthContext, Depends(require_roles("VENDOR"))]


@router.get(
    "/service-areas/active",
    response_model=list[ServiceAreaResponse],
    summary="List currently active operational service areas (initially Indore only)",
)
def list_active_service_areas(db: Annotated[Session, Depends(get_db)]) -> list[ServiceAreaResponse]:
    ensure_default_service_areas(db)
    db.commit()
    rows = db.scalars(
        select(ServiceArea)
        .where(ServiceArea.is_active.is_(True))
        .order_by(ServiceArea.city.asc())
    ).all()
    return [ServiceAreaResponse.model_validate(r) for r in rows]


@router.post(
    "/service-areas/validate",
    response_model=ServiceAddressValidateResponse,
    summary="Validate whether a service delivery/coordination address is eligible",
)
def validate_service_address(
    payload: ServiceAddressValidateRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ServiceAddressValidateResponse:
    order_obj: Order | None = None
    if payload.order_id is not None:
        # Require authenticated order participant or ADMIN when checking per-order exceptions
        # so unauthenticated/unrelated callers cannot enumerate exception status.
        ctx = get_current_auth_context(request=request, db=db, settings=settings)
        order_obj = db.get(Order, payload.order_id)
        if order_obj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Order not found."
            )
        is_admin = "ADMIN" in ctx.roles
        is_client = order_obj.client_user_id == ctx.user.id
        is_vendor = False
        if "VENDOR" in ctx.roles:
            vp = db.scalar(select(VendorProfile).where(VendorProfile.user_id == ctx.user.id))
            is_vendor = vp is not None and order_obj.vendor_profile_id == vp.id
        if not (is_admin or is_client or is_vendor):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Order not found."
            )
    eligible, area, message, exception_applied = validate_service_location(
        db,
        city=payload.city,
        state=payload.state,
        pin_code=payload.pin_code,
        country=payload.country,
        order=order_obj,
    )
    db.commit()
    return ServiceAddressValidateResponse(
        eligible=eligible,
        service_area_name=area.name if area else None,
        exception_applied=exception_applied,
        city=payload.city.strip(),
        state=payload.state.strip(),
        pin_code=payload.pin_code.strip(),
        message=message,
    )


@router.get(
    "/writers/nearby",
    summary="Discover eligible nearby writers inside active Indore area (Haversine + capacity)",
)
def discover_nearby_writers(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
    area: Annotated[str | None, Query(max_length=120)] = None,
    pin_code: Annotated[str | None, Query(max_length=12)] = None,
    min_results: Annotated[int, Query(ge=1, le=20)] = 3,
    limit: Annotated[int, Query(ge=1, le=30)] = 12,
) -> dict:
    ip = get_client_ip(request)
    rate_limiter.check(
        f"writers_nearby:ip:{ip}",
        limit=settings.rate_limit_nearby_search_max,
        window_seconds=settings.rate_limit_nearby_search_window_seconds,
    )
    ensure_default_service_areas(db)
    db.commit()

    active_cities = {
        a.city.strip().lower()
        for a in db.scalars(select(ServiceArea).where(ServiceArea.is_active.is_(True))).all()
    }

    # Fetch discoverable non-suspended writers in active service city (single query + bulk count)
    candidates = list(
        db.scalars(
            select(VendorProfile)
            .where(
                VendorProfile.is_publicly_visible.is_(True),
                VendorProfile.status != VendorProfileStatus.SUSPENDED.value,
            )
            .options(selectinload(VendorProfile.subjects))
        ).all()
    )

    eligible_writers = [
        vp
        for vp in candidates
        if (vp.service_city or vp.city or "").strip().lower() in active_cities
    ]

    if area and area.strip():
        area_lc = area.strip().lower()
        eligible_writers = [
            vp
            for vp in eligible_writers
            if any(area_lc in str(a).lower() for a in (vp.service_areas or []))
        ]

    if pin_code and pin_code.strip():
        pc = pin_code.strip()
        eligible_writers = [
            vp
            for vp in eligible_writers
            if pc in [str(p).strip() for p in (vp.service_pin_codes or [])]
        ]

    if (lat is None) != (lng is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Both lat and lng query parameters must be provided together.",
        )

    has_coords = lat is not None and lng is not None
    radii = parse_radii_km(settings.nearby_radii_km)
    selected_radius_km: float | None = None
    distance_map: dict[uuid.UUID, float | None] = {}
    within_boundary = True

    if has_coords and lat is not None and lng is not None:
        in_area, matched_area, _ = is_within_active_service_area_boundary(
            db, latitude=lat, longitude=lng
        )
        if not in_area:
            return {
                "active_cities": sorted(c.title() for c in active_cities),
                "within_service_area": False,
                "radius_km_used": None,
                "total": 0,
                "message": (
                    "Provided coordinates are outside the active service-area boundary. "
                    f"Active cities: {', '.join(sorted(c.title() for c in active_cities))}."
                ),
                "items": [],
            }

        for vp in eligible_writers:
            if vp.service_latitude is not None and vp.service_longitude is not None:
                distance_map[vp.id] = haversine_km(
                    lat, lng, float(vp.service_latitude), float(vp.service_longitude)
                )
            else:
                distance_map[vp.id] = None

        matched_pool: list[VendorProfile] = []
        max_area_radius = (
            float(matched_area.radius_km)
            if matched_area and matched_area.radius_km
            else max(radii)
        )
        for r in radii:
            effective_r = min(r, max_area_radius)
            within = [
                vp
                for vp in eligible_writers
                if distance_map.get(vp.id) is not None and distance_map[vp.id] <= effective_r  # type: ignore[operator]
            ]
            selected_radius_km = effective_r
            matched_pool = within
            if len(within) >= min_results:
                break
        ranked_pool = matched_pool
    else:
        ranked_pool = eligible_writers

    active_counts = get_bulk_active_order_counts(db, [vp.id for vp in ranked_pool])

    # Ranking priority (capacity ALWAYS overrides distance):
    # 1) Verified, available, 0 active, nearest first
    # 2) Verified, available, 1 active, nearest first
    # 3) Verified, available, 2 active, nearest first
    # 4) Full-capacity (3 active), nearest first
    # 5) Unavailable writers
    def _rank_key(vp: VendorProfile) -> tuple[int, int, float, float, str]:
        cnt = active_counts.get(vp.id, 0)
        if not vp.is_available:
            bucket = 5
        elif cnt >= MAX_ACTIVE_ORDERS:
            bucket = 4
        else:
            bucket = cnt
        verified_rank = 0 if vp.status == VendorProfileStatus.VERIFIED.value else 1
        dist_val = distance_map.get(vp.id)
        dist_rank = dist_val if dist_val is not None else 9999.0
        exp_rank = -(vp.total_experience_years or 0.0)
        return (bucket, verified_rank, dist_rank, exp_rank, str(vp.id))

    ranked_pool.sort(key=_rank_key)
    page_items = ranked_pool[:limit]

    return {
        "active_cities": sorted(c.title() for c in active_cities),
        "within_service_area": within_boundary,
        "radius_km_used": selected_radius_km,
        "total": len(ranked_pool),
        "items": [
            {
                "vendor_id": str(vp.id),
                "display_name": vp.display_name,
                "headline": vp.headline,
                "service_city": vp.service_city or vp.city,
                "service_areas": vp.service_areas or [],
                "accepts_in_person": vp.accepts_in_person,
                "accepts_remote": vp.accepts_remote,
                "is_verified": vp.status == VendorProfileStatus.VERIFIED.value,
                "availability_label": compute_availability_label(
                    active_order_count=active_counts.get(vp.id, 0),
                    is_writer_available=vp.is_available,
                ),
                "can_accept_new_orders": (
                    vp.is_available and active_counts.get(vp.id, 0) < MAX_ACTIVE_ORDERS
                ),
                "approx_distance_km": distance_map.get(vp.id),
                "subjects": [s.subject for s in vp.subjects[:5]],
            }
            for vp in page_items
        ],
    }


# ---------------------------------------------------------------------------
# VENDOR SERVICE LOCATION MANAGEMENT
# ---------------------------------------------------------------------------


@router.get("/vendor/profile/service-location")
def get_vendor_service_location(
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    vp = db.scalar(select(VendorProfile).where(VendorProfile.user_id == ctx.user.id))
    if vp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vendor profile not found."
        )
    return {
        "service_city": vp.service_city,
        "service_areas": vp.service_areas or [],
        "service_pin_codes": vp.service_pin_codes or [],
        "service_latitude": vp.service_latitude,
        "service_longitude": vp.service_longitude,
        "accepts_in_person": vp.accepts_in_person,
        "accepts_remote": vp.accepts_remote,
    }


@router.put(
    "/vendor/profile/service-location",
    dependencies=[Depends(verify_csrf_token)],
)
def update_vendor_service_location(
    payload: WriterServiceLocationUpdateRequest,
    ctx: VendorAuth,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    vp = db.scalar(select(VendorProfile).where(VendorProfile.user_id == ctx.user.id))
    if vp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vendor profile not found."
        )
    vp.service_city = payload.service_city.strip()
    vp.service_areas = [a.strip() for a in payload.service_areas if a.strip()][:25]
    vp.service_pin_codes = [p.strip() for p in payload.service_pin_codes if p.strip()][:25]
    vp.service_latitude = payload.service_latitude
    vp.service_longitude = payload.service_longitude
    vp.accepts_in_person = payload.accepts_in_person
    vp.accepts_remote = payload.accepts_remote
    db.commit()
    return {
        "service_city": vp.service_city,
        "service_areas": vp.service_areas,
        "service_pin_codes": vp.service_pin_codes,
        "service_latitude": vp.service_latitude,
        "service_longitude": vp.service_longitude,
        "accepts_in_person": vp.accepts_in_person,
        "accepts_remote": vp.accepts_remote,
    }


# ---------------------------------------------------------------------------
# ADMIN SERVICE-AREA MANAGEMENT & AUDITED EXCEPTIONS
# ---------------------------------------------------------------------------


@router.get("/admin/service-areas", response_model=list[ServiceAreaResponse])
def admin_list_service_areas(
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[ServiceAreaResponse]:
    _ = ctx
    ensure_default_service_areas(db)
    db.commit()
    rows = db.scalars(select(ServiceArea).order_by(ServiceArea.city.asc())).all()
    return [ServiceAreaResponse.model_validate(r) for r in rows]


@router.post(
    "/admin/service-areas",
    response_model=ServiceAreaResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_create_service_area(
    payload: ServiceAreaCreateRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ServiceAreaResponse:
    existing = db.scalar(select(ServiceArea).where(ServiceArea.name == payload.name.strip()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A service area with that name already exists.",
        )
    area = ServiceArea(
        name=payload.name.strip(),
        city=payload.city.strip(),
        state=payload.state.strip(),
        country=payload.country.strip(),
        pin_codes=[p.strip() for p in payload.pin_codes if p.strip()],
        pin_prefix=payload.pin_prefix.strip() if payload.pin_prefix else None,
        center_latitude=payload.center_latitude,
        center_longitude=payload.center_longitude,
        radius_km=payload.radius_km,
        is_active=payload.is_active,
    )
    db.add(area)
    db.flush()
    db.add(
        LocationAuditEvent(
            service_area_id=area.id,
            actor_user_id=ctx.user.id,
            action="SERVICE_AREA_CREATED",
            reason=payload.reason,
            metadata_json={"city": area.city, "is_active": area.is_active},
        )
    )
    db.commit()
    return ServiceAreaResponse.model_validate(area)


@router.patch(
    "/admin/service-areas/{area_id}",
    response_model=ServiceAreaResponse,
    dependencies=[Depends(verify_csrf_token)],
)
def admin_update_service_area(
    area_id: uuid.UUID,
    payload: ServiceAreaUpdateRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> ServiceAreaResponse:
    area = db.get(ServiceArea, area_id)
    if area is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service area not found.")
    if payload.pin_codes is not None:
        area.pin_codes = [p.strip() for p in payload.pin_codes if p.strip()]
    if payload.pin_prefix is not None:
        area.pin_prefix = payload.pin_prefix.strip() or None
    if payload.radius_km is not None:
        area.radius_km = payload.radius_km
    if payload.is_active is not None:
        area.is_active = payload.is_active
    area.updated_at = datetime.now(UTC)
    db.add(
        LocationAuditEvent(
            service_area_id=area.id,
            actor_user_id=ctx.user.id,
            action="SERVICE_AREA_UPDATED",
            reason=payload.reason,
            metadata_json={"city": area.city, "is_active": area.is_active},
        )
    )
    db.commit()
    return ServiceAreaResponse.model_validate(area)


@router.post(
    "/admin/orders/{order_id}/service-area-exception",
    dependencies=[Depends(verify_csrf_token)],
    summary="Record a documented admin service-area exception for an order",
)
def admin_log_service_area_exception(
    order_id: uuid.UUID,
    payload: ServiceAreaUpdateRequest,
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    now = datetime.now(UTC)
    order.service_area_exception_approved = True
    order.service_area_exception_by_user_id = ctx.user.id
    order.service_area_exception_at = now
    order.service_area_exception_reason = payload.reason.strip()
    order.updated_at = now
    db.add(
        LocationAuditEvent(
            order_id=order.id,
            actor_user_id=ctx.user.id,
            action="SERVICE_AREA_EXCEPTION_APPROVED",
            reason=payload.reason.strip(),
            metadata_json={"order_number": order.order_number},
        )
    )
    db.commit()
    return {
        "status": "approved",
        "order_id": str(order.id),
        "service_area_exception_approved": True,
        "approved_at": now.isoformat(),
    }


@router.get("/admin/location-audit-events", response_model=list[LocationAuditEventResponse])
def admin_list_location_audit_events(
    ctx: AdminAuth,
    db: Annotated[Session, Depends(get_db)],
) -> list[LocationAuditEventResponse]:
    _ = ctx
    rows = db.scalars(
        select(LocationAuditEvent).order_by(LocationAuditEvent.created_at.desc()).limit(100)
    ).all()
    return [LocationAuditEventResponse.model_validate(r) for r in rows]
