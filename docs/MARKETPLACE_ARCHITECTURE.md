# Writer Marketplace & Discovery Architecture (Phase 4)

## Overview

Phase 4 introduces the **public writer marketplace (`/writers`)**, **detailed public vendor profile pages (`/writers/[vendor_id]`)**, and **vendor marketplace visibility settings (`/vendor/profile/visibility`)**. No Phase 5 pricing engine, ratings, or booking features are included.

## Search, Filtering & Sorting (`backend/app/api/v1/endpoints/writers.py`)

- **Database:** Single PostgreSQL database using `ILIKE`, `EXISTS` subqueries, eager `selectinload()` (avoiding N+1 queries), and dedicated indexes (`ix_vendor_profiles_public_discovery`, `ix_vendor_subjects_subject`, `ix_vendor_languages_language`).
- **Search fields:** `display_name`, `headline`, `bio`, `experience_description`, `subjects`, `languages`, and `educations` (`qualification`, `degree_course`, `field_of_study`).
- **Filters:** `subject`, `language`, `work_type`, `min_experience`, `max_experience`, `availability`, `verified`, `qualification`, `degree_course`. Multiple filters compose via `AND`; invalid ranges (`min_experience > max_experience`) return `422`.
- **Sorting:** `recent`, `experience_desc`, `experience_asc`, `name_asc`, `name_desc`, each paired with deterministic tie-breaker `VendorProfile.id.asc()`.
- **Pagination:** Backend-enforced `page >= 1` and `1 <= page_size <= 48` (default `12`).

## Privacy & Public/Private Separation

- Public endpoints return dedicated `PublicWriterCard` / `PublicWriterDetail` schemas that strictly omit `user_id`, email, phone, rejection notes, and verification logs.
- Vendors with `is_publicly_visible = False` or `status = "SUSPENDED"` are excluded from search results and return `404` on detail and public media endpoints.
- Vendors control `is_publicly_visible`, section visibility (`public_sections`), and per-item portfolio/sample visibility via `PUT /api/v1/vendor/profile/visibility` (synced to attached `media_files.visibility`).
- Public media is served exclusively via `GET /api/v1/writers/media/{media_id}` when `media.visibility == "PUBLIC"` and the owning vendor is publicly visible and not suspended.


## Smart Availability Sorting & Capacity Integration (Sections 15 & 16)

- **Hard platform limit:** `MAX_ACTIVE_ORDERS = 3` per writer (`backend/app/services/capacity.py`). Writers cannot increase this limit.
- **Active statuses:** All `OrderStatus` values except `COMPLETED` and `CANCELLED` (including `DISPUTED` and `CANCEL_REQUESTED`) continue counting toward active capacity.
- **Default marketplace sort (`sort=availability`):** Uses a single grouped SQL query (`get_bulk_active_order_counts`) to rank discoverable writers deterministically without N+1 queries:
  1. Available writers with `0` active orders (`AVAILABLE`)
  2. Available writers with `1` active order (`LIMITED_AVAILABILITY`)
  3. Available writers with `2` active orders (`LIMITED_AVAILABILITY`)
  4. Writers at full capacity (`3` active orders, `CURRENTLY_UNAVAILABLE` — still visible, never hidden)
  5. Unavailable writers (`is_available = false`, `CURRENTLY_UNAVAILABLE`)
  - Deterministic secondary tie-breaker: verified status first, higher experience years, `vendor_profile_id ASC`.
- **Privacy:** Public cards and details expose only `availability_label` and `can_accept_new_orders`—never exact active order counts, client details, or upcoming deadlines.
- **Non-bypassable enforcement:** Explicit sort options (`recent`, `experience_desc`, `experience_asc`, `name_asc`, `name_desc`) never bypass capacity restrictions on quotation acceptance or order creation.


### Scaling Limitation (`sort=availability`)
- Default `sort="availability"` currently sorts all matching discoverable `VendorProfile` rows in Python memory after a single bulk `GROUP BY` query (`get_bulk_active_order_counts`). This avoids N+1 queries and keeps deterministic tie-breaking, but should be migrated to a SQL `LEFT JOIN` + `ORDER BY` + `LIMIT/OFFSET` query before large-scale catalog growth.
