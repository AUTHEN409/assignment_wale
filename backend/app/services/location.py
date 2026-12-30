"""Phase 8 (Revised) Indore-only Service Area validation & Haversine nearby writer discovery.

- Initial operational city: Indore, Madhya Pradesh, India.
- Never trusts browser GPS or IP alone for eligibility — validates the service address
  city/state/PIN code against active DB `service_areas` records.
- Uses Haversine formula for distance calculations (no PostGIS dependency required).
- Never fabricates distances or coordinates.
- Configurable radius expansion (default 5 -> 10 -> 15 km), never leaving active Indore.
"""

from __future__ import annotations

import math
import re
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.location import ServiceArea

INDORE_CENTER_LAT = Decimal("22.719600")
INDORE_CENTER_LNG = Decimal("75.857700")
PIN_CODE_RE = re.compile(r"^\d{6}$")


def ensure_default_service_areas(db: Session) -> list[ServiceArea]:
    """Ensure the default active Indore service area exists (idempotent)."""
    existing = list(db.scalars(select(ServiceArea)).all())
    if existing:
        return existing
    indore = ServiceArea(
        name="Indore City",
        city="Indore",
        state="Madhya Pradesh",
        country="India",
        pin_codes=[],
        pin_prefix="452",
        center_latitude=INDORE_CENTER_LAT,
        center_longitude=INDORE_CENTER_LNG,
        radius_km=Decimal("25.00"),
        is_active=True,
    )
    db.add(indore)
    db.flush()
    return [indore]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute approximate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2.0) ** 2 + (
        math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(r * c, 2)


def is_within_active_service_area_boundary(
    db: Session,
    *,
    latitude: float,
    longitude: float,
) -> tuple[bool, ServiceArea | None, float | None]:
    """Validate client GPS coordinates against active service area center & radius_km."""
    ensure_default_service_areas(db)
    active_areas = list(
        db.scalars(select(ServiceArea).where(ServiceArea.is_active.is_(True))).all()
    )
    for area in active_areas:
        if (
            area.center_latitude is not None
            and area.center_longitude is not None
            and area.radius_km is not None
        ):
            dist = haversine_km(
                latitude,
                longitude,
                float(area.center_latitude),
                float(area.center_longitude),
            )
            if dist <= float(area.radius_km):
                return True, area, dist
    return False, None, None


def validate_service_location(
    db: Session,
    *,
    city: str,
    state: str,
    pin_code: str,
    country: str = "India",
    order=None,
) -> tuple[bool, ServiceArea | None, str, bool]:
    """Validate whether a service delivery/coordination address is inside an active area.

    If `order` has an explicit admin-approved service-area exception persisted on it,
    returns (True, None, reason_message, True) strictly for that order.
    Returns (is_eligible, matched_service_area, message, exception_applied).
    """
    ensure_default_service_areas(db)
    norm_city = city.strip().lower()
    norm_state = state.strip().lower()
    norm_pin = pin_code.strip()
    norm_country = country.strip().lower()

    if not PIN_CODE_RE.match(norm_pin):
        return False, None, "PIN code must be a valid 6-digit Indian postal code.", False

    if order is not None and bool(getattr(order, "service_area_exception_approved", False)):
        return (
            True,
            None,
            (
                "Address approved under an explicit administrator service-area exception "
                "for this order."
            ),
            True,
        )

    active_areas = list(
        db.scalars(select(ServiceArea).where(ServiceArea.is_active.is_(True))).all()
    )
    if not active_areas:
        return (
            False,
            None,
            "No service areas are currently active. New orders are temporarily paused.",
            False,
        )

    for area in active_areas:
        if (
            area.city.strip().lower() == norm_city
            and area.state.strip().lower() == norm_state
            and area.country.strip().lower() == norm_country
        ):
            explicit_pins = [str(p).strip() for p in (area.pin_codes or []) if str(p).strip()]
            if explicit_pins:
                if norm_pin in explicit_pins:
                    return (
                        True,
                        area,
                        f"Address is eligible under service area '{area.name}'.",
                        False,
                    )
                continue
            if area.pin_prefix:
                if norm_pin.startswith(area.pin_prefix.strip()):
                    return (
                        True,
                        area,
                        f"Address is eligible under service area '{area.name}'.",
                        False,
                    )
                continue
            return (
                True,
                area,
                f"Address is eligible under service area '{area.name}'.",
                False,
            )

    active_cities = ", ".join(sorted({a.city for a in active_areas}))
    return (
        False,
        None,
        (
            f"Service is currently unavailable in {city.strip()}, {state.strip()} "
            f"(PIN {norm_pin}). Active service city: {active_cities}."
        ),
        False,
    )


def parse_radii_km(raw: str) -> list[float]:
    parsed: list[float] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            val = float(part)
            if val > 0:
                parsed.append(val)
        except ValueError:
            continue
    return sorted(parsed) if parsed else [5.0, 10.0, 15.0]
