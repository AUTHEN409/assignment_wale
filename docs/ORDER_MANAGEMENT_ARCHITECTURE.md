# Order Management Architecture (Phase 6)

## Overview

Phase 6 implements the **Order Management System** for Assignment Wale / Acadly, converting accepted quotations from Phase 5 into immutable, transaction-safe orders with role-gated lifecycle transitions, deadlines, milestones, physical material logistics coordination, cancellations, disputes, and Phase 7 communication integration hooks.

## Order Creation Flow (Quote → Order)

1. Client calls `POST /api/v1/client/quotations/{request_id}/quotes/{quote_id}/accept`.
2. `accept_quote` locks the `QuotationRequest` row (`SELECT ... FOR UPDATE` on PostgreSQL), expires stale quotes, and verifies the quote is `PENDING` and non-expired.
3. Within the **same database transaction**, `create_order_from_accepted_quotation(...)` executes:
   - Checks for an existing order by `accepted_quotation_id` and `quotation_request_id` (idempotent).
   - Generates a unique human-readable `order_number` (`AW-YYYYMMDD-XXXXXX`).
   - Copies immutable `requirements_snapshot` and `pricing_snapshot`.
   - Copies `currency`, `agreed_amount`, `platform_commission_amount`, and `writer_expected_earnings`.
   - Sets initial status to `AWAITING_MATERIAL` for `HANDWRITTEN` work mode, or `CONFIRMED` for `DIGITAL`.
   - Creates a unique `conversation_reference_id` and `conversation_channels` (`CLIENT_VENDOR_ADMIN_GROUP`, `ADMIN_CLIENT`, `ADMIN_VENDOR`) for Phase 7 chat readiness.
   - Initializes an immutable `OrderStatusHistory` entry (`NONE` → initial status) and an `OrderLogistics` row (`NOT_REQUIRED`).
4. DB-level `UNIQUE` constraints on `orders.quotation_request_id`, `orders.accepted_quotation_id`, `orders.order_number`, and `orders.conversation_reference_id` prevent duplicate order creation under concurrent requests. Any `IntegrityError` race is caught safely inside a savepoint (`db.begin_nested()`).

## Order State Machine

All status transitions are centralized in `ALLOWED_TRANSITIONS` inside `backend/app/services/orders.py`:

| Actor | Current Status | Permitted Next Statuses |
| --- | --- | --- |
| `CLIENT` | `SUBMITTED` | `COMPLETED`, `REVISION_REQUESTED`, `DISPUTED` |
| `CLIENT` | `CONFIRMED`, `AWAITING_MATERIAL`, `MATERIAL_PICKUP_SCHEDULED`, `MATERIAL_IN_TRANSIT`, `MATERIAL_RECEIVED`, `IN_PROGRESS`, `REVISION_REQUESTED` | `CANCEL_REQUESTED`, `DISPUTED` |
| `VENDOR` | `CONFIRMED` | `IN_PROGRESS`, `AWAITING_MATERIAL`, `CANCEL_REQUESTED`, `DISPUTED` |
| `VENDOR` | `MATERIAL_RECEIVED` | `IN_PROGRESS`, `CANCEL_REQUESTED`, `DISPUTED` |
| `VENDOR` | `IN_PROGRESS` | `SUBMITTED`, `CANCEL_REQUESTED`, `DISPUTED` |
| `VENDOR` | `REVISION_REQUESTED` | `IN_PROGRESS`, `SUBMITTED`, `DISPUTED` |
| `ADMIN` | Any non-terminal status | Any other status (mandatory `reason` required) |

Terminal statuses: `COMPLETED`, `CANCELLED`. Every transition appends an immutable `order_status_history` row and updates milestone timestamps (`started_at`, `submitted_at`, `completed_at`, `cancelled_at`).

## Role-Based Data Separation & Privacy

- **Client serializer (`ClientOrderResponse`)**: Excludes `order_internal_notes` and `OrderDispute.admin_notes`.
- **Vendor serializer (`VendorOrderResponse`)**: Excludes `order_internal_notes` and `OrderDispute.admin_notes`. Redacts `pickup_address`, `pickup_contact_name`, and `pickup_contact_phone` unless logistics status is in `VENDOR_VISIBLE_LOGISTICS_STATUSES` (`SCHEDULED`, `PICKED_UP`, `IN_TRANSIT`, `RECEIVED_BY_WRITER`, `RETURN_REQUESTED`, `RETURN_SCHEDULED`, `RETURN_IN_TRANSIT`).
- **Admin serializer (`AdminOrderResponse`)**: Exposes full operational details including internal notes, dispute `admin_notes`, logistics contacts, and financial commission breakdown.

## Physical Material Logistics

No courier marketplace, file upload infrastructure, or live GPS tracking is implemented in Phase 6. `order_logistics` stores pickup/return metadata and `pickup_proof_ref`/`delivery_proof_ref` string placeholders for future secure file integration. When an admin updates logistics status to `SCHEDULED`, `PICKED_UP`/`IN_TRANSIT`, or `RECEIVED_BY_WRITER`, non-terminal order status automatically synchronizes via `sync_order_status_from_logistics(...)` and records an audit entry.

## Deadlines & Milestones

Vendors cannot silently extend `agreed_deadline_at`. Extensions create an `order_deadline_changes` record preserving `previous_deadline_at` until approved by the client or an admin.

## Phase 7+ Out-of-Scope Boundaries

Explicitly NOT implemented in Phase 6:
- Real-time chat/messaging (only `conversation_reference_id` and `conversation_channels` hooks exist)
- Order file delivery/upload infrastructure
- Payment gateway collection, refunds, or vendor payouts
- Notes Marketplace
- Reviews and ratings
- Real-time GPS tracking
