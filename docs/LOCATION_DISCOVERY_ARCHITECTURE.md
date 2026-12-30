# Indore Service-Area & Location-Based Writer Discovery Architecture (Phase 8)

## Overview

Initial operations are restricted to **Indore city, Madhya Pradesh, India** via a configurable `service_areas` table. Location-based nearby discovery helps clients find eligible nearby writers while strictly preserving privacy and hard capacity rules.

## Service-Area Validation

- Default active area auto-seeded: `Indore City` (`city="Indore"`, `state="Madhya Pradesh"`, `country="India"`, `pin_prefix="452"`, `center=(22.7196, 75.8577)`, `radius_km=25.00`).
- `POST /api/v1/service-areas/validate` checks submitted service **address** (city, state, country, 6-digit PIN code) on the backend — never trusting browser GPS or IP geolocation alone.
- Admins manage areas via `/admin/service-areas` and record documented order exceptions with mandatory reasons in `location_audit_events`.

## Nearby Writer Discovery (`GET /api/v1/writers/nearby`)

- **Explicit client consent:** `NearbyWriterPanel` requests browser geolocation only after clicking **Use My Location**. Denied/timed-out/unavailable permissions fall back cleanly to manual area/PIN input.
- **Zero persistence of client coordinates:** Client `lat`/`lng` are processed transiently in memory for Haversine distance ranking and never persisted.
- **Radius expansion strictly inside Indore:** Expands `5 km → 10 km → 15 km` until `min_results` are found, never pulling in outside-Indore writers (e.g. Bhopal).
- **Capacity-first ranking:**
  1. Verified, available writers with `0` active orders, nearest first
  2. Verified, available writers with `1` active order, nearest first
  3. Verified, available writers with `2` active orders, nearest first
  4. Full-capacity writers (`3` active orders), nearest first
  5. Unavailable writers
  - Tie-breaker: experience descending, `vendor_id ASC`.
- **Privacy:** Exact writer home addresses and raw `service_latitude`/`service_longitude` are never exposed publicly — only approximate `approx_distance_km` and `service_areas`.

## Scaling Note

Distance ranking currently evaluates eligible writers within the active city in Python memory after a single bulk `GROUP BY` active-order count query (no N+1 queries, no PostGIS dependency required). Consider PostGIS or bounding-box SQL pre-filtering when scaling beyond a single metro city.


## GPS Boundary Enforcement & Per-Order Service-Area Exceptions (Remediation)
- `GET /api/v1/writers/nearby?lat=&lng=` validates coordinates against each active `ServiceArea`'s `(center_latitude, center_longitude, radius_km)`. Coordinates outside the boundary return `within_service_area: false`, `items: []`, `total: 0`.
- Radius expansion (`5 → 10 → 15 km`) is capped by the matched active service area's `radius_km`.
- `POST /api/v1/admin/orders/{order_id}/service-area-exception` persists `service_area_exception_approved=true`, `_by_user_id`, `_at`, and `_reason` directly on `orders`, plus an immutable `location_audit_events` entry.
- `POST /api/v1/service-areas/validate` honors an approved exception **strictly for that `order_id`** (`exception_applied: true`); all other orders remain Indore-restricted.


## Quotation Service Location → Order Integration (Migration `0010`)
- `POST /api/v1/client/quotations` now requires `service_address`, `service_city`, `service_state`, and 6-digit `service_pin_code` (plus optional `service_landmark` and paired `service_latitude`/`service_longitude`).
- Validated server-side via `validate_service_location(...)` before persisting the snapshot and matched `service_area_id`.
- On `POST /api/v1/client/quotations/{request_id}/quotes/{quote_id}/accept`, the saved location is **revalidated** against currently active service areas before any mutation (no per-order exception bypass applies to uncreated orders). If eligible, all 8 location fields copy atomically into the new `Order`.
- Public writer marketplace APIs never expose client service addresses or coordinates.
