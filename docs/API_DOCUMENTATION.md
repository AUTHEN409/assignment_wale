# Acadly REST API Documentation (`/api/v1`)

Interactive OpenAPI docs are available in non-production environments at `/docs` and `/redoc`.

## Health & System
- `GET /api/v1/health` — Safe service availability and DB configuration indicator.

## Authentication & RBAC (Phase 2)
- `POST /api/v1/auth/register` — Register `CLIENT` or `VENDOR` (`ADMIN` rejected).
- `POST /api/v1/auth/login` — Email/password login (rate-limited + lockout).
- `POST /api/v1/auth/refresh` — Rotate refresh token (CSRF required; reuse revokes family).
- `POST /api/v1/auth/logout` — Revoke current session & clear cookies (CSRF required).
- `GET /api/v1/auth/me` — Authenticated user profile & authoritative roles.
- `GET /api/v1/auth/sessions` / `DELETE /api/v1/auth/sessions/{session_id}` — Session management.
- `POST /api/v1/auth/verify-email` / `POST /api/v1/auth/resend-verification` — Email verification.
- `POST /api/v1/auth/forgot-password` / `POST /api/v1/auth/reset-password` — Password reset.
- `GET /api/v1/auth/oauth/google/start` / `POST /api/v1/auth/oauth/google/callback` / `POST /api/v1/auth/oauth/onboarding` — Google OAuth 2.0 + role onboarding.
- `GET /api/v1/client/me`, `GET /api/v1/vendor/me`, `GET /api/v1/admin/me` — Role portal checks.
- `PATCH /api/v1/admin/users/{user_id}/role` — Admin-only role assignment (CSRF required).

## Client Profile (Phase 3 — `CLIENT` only)
- `GET /api/v1/client/profile` — View own private profile.
- `POST /api/v1/client/profile` — Create client profile (`409` if duplicate).
- `PATCH /api/v1/client/profile` — Update own profile.
- `GET /api/v1/client/profile/completion` — Backend-calculated completion breakdown.
- `POST /api/v1/client/profile/photo` / `DELETE /api/v1/client/profile/photo` — Manage profile photo.

## Vendor Profile (Phase 3 — `VENDOR` only)
- `GET /api/v1/vendor/profile`, `POST /api/v1/vendor/profile`, `PATCH /api/v1/vendor/profile`
- `GET /api/v1/vendor/profile/completion`
- `POST /api/v1/vendor/profile/photo`, `DELETE /api/v1/vendor/profile/photo`
- `POST /api/v1/vendor/profile/submit-verification`, `GET /api/v1/vendor/profile/verification-status`
- `GET|POST /api/v1/vendor/profile/education`, `PATCH|DELETE /api/v1/vendor/profile/education/{education_id}`
- `GET|PUT /api/v1/vendor/profile/subjects`
- `GET|PUT /api/v1/vendor/profile/languages`
- `GET|POST /api/v1/vendor/profile/portfolio`, `PATCH|DELETE /api/v1/vendor/profile/portfolio/{item_id}`
- `GET|POST /api/v1/vendor/profile/samples`, `DELETE /api/v1/vendor/profile/samples/{sample_id}`
- `GET|PUT /api/v1/vendor/profile/availability`

## Media (Phase 3 — Authenticated)
- `POST /api/v1/media/upload` — Multipart upload (`file`, `purpose`, `visibility`; rate-limited + CSRF).
- `GET /api/v1/media/{media_id}/content` — Owner/ADMIN access for `PRIVATE` files (`X-Content-Type-Options: nosniff`).
- `DELETE /api/v1/media/{media_id}` — Owner only; detaches references and deletes stored object.

## Admin Vendor Verifications (Phase 3 — `ADMIN` only)
- `GET /api/v1/admin/vendor-verifications?status=&page=1&page_size=20`
- `GET /api/v1/admin/vendor-verifications/{vendor_id}`
- `POST /api/v1/admin/vendor-verifications/{vendor_id}/approve`
- `POST /api/v1/admin/vendor-verifications/{vendor_id}/reject` *(mandatory `reason`)*
- `POST /api/v1/admin/vendor-verifications/{vendor_id}/suspend` *(mandatory `reason`)*


## Public Writer Marketplace (Phase 4)
- `GET /api/v1/writers` — Search, filter, sort, and paginate publicly discoverable writers (rate-limited).
- `GET /api/v1/writers/filters` — Return available filter options from discoverable writers + defaults.
- `GET /api/v1/writers/{vendor_id}` — Detailed public writer profile respecting visibility settings (`404` if hidden/suspended/missing).
- `GET /api/v1/writers/media/{media_id}` — Serve `PUBLIC` media attached to a discoverable non-suspended vendor (`404` otherwise).

## Vendor Visibility Settings (Phase 4 — `VENDOR` only)
- `GET /api/v1/vendor/profile/visibility` — Fetch public visibility toggle, section flags, and portfolio/sample visibilities.
- `PUT /api/v1/vendor/profile/visibility` — Update visibility settings & per-item overrides (CSRF required; ownership verified; cannot modify verification status).


## Pricing & Quotations (Phase 5)
- `GET /api/v1/pricing/services` — Public active academic service categories.
- `GET /api/v1/pricing/vendors/{vendor_id}` — Active public pricing configs for a discoverable vendor.
- `POST /api/v1/pricing/estimate` — Server-side Decimal price estimate (rate-limited).
- `GET|POST /api/v1/vendor/pricing`, `PATCH|DELETE /api/v1/vendor/pricing/{pricing_id}` — Vendor pricing CRUD (`VENDOR` + CSRF).
- `POST /api/v1/client/quotations` — Submit quotation request (rate-limited + CSRF + `idempotency_key`).
- `GET /api/v1/client/quotations`, `GET /api/v1/client/quotations/{request_id}` — Client quotation list/detail.
- `POST /api/v1/client/quotations/{request_id}/quotes/{quote_id}/accept` — Accept valid non-expired quote (row-locked).
- `POST /api/v1/client/quotations/{request_id}/quotes/{quote_id}/reject`, `POST .../cancel` — Reject quote / cancel request.
- `GET /api/v1/vendor/quotations`, `GET /api/v1/vendor/quotations/{request_id}` — Incoming requests for vendor.
- `POST /api/v1/vendor/quotations/{request_id}/quote` — Issue or revise versioned quote with immutable snapshot.
- `POST /api/v1/vendor/quotations/{request_id}/reject` — Decline incoming request.
- `GET|PUT /api/v1/admin/pricing/policies/{policy_scope}` — Admin pricing policy (`WRITER_QUOTATION`, `NOTES_MARKETPLACE`).
- `GET|POST /api/v1/admin/pricing/services`, `PATCH /api/v1/admin/pricing/services/{category_id}` — Admin service categories.
- `GET /api/v1/admin/pricing/audit-logs` — Immutable admin pricing change audit trail.
- `GET /api/v1/admin/quotations`, `GET /api/v1/admin/quotations/{request_id}` — Admin quotation oversight & stats.


## Phase 6 — Order Management Endpoints

All mutations require `X-CSRF-Token` double-submit header and HttpOnly session cookies. Object-level ownership is strictly enforced (`404` on cross-user access, `403` on wrong role).

### Client Endpoints (`/api/v1/client/orders`)
- `GET /api/v1/client/orders` — List authenticated client's orders (`status`, `search`, `page`, `page_size`).
- `GET /api/v1/client/orders/{order_id}` — Order detail (`ClientOrderResponse`, omits internal notes & dispute `admin_notes`).
- `POST /api/v1/client/orders/{order_id}/confirm-completion` — Transition `SUBMITTED` → `COMPLETED`.
- `POST /api/v1/client/orders/{order_id}/request-revision` — Transition `SUBMITTED` → `REVISION_REQUESTED`.
- `POST /api/v1/client/orders/{order_id}/cancel-request` — Request cancellation (`CANCEL_REQUESTED`).
- `POST /api/v1/client/orders/{order_id}/disputes` — Open dispute (`DISPUTED`).
- `POST /api/v1/client/orders/{order_id}/deadline-requests/{change_id}/review` — Approve/reject vendor deadline extension.
- `PUT /api/v1/client/orders/{order_id}/logistics` — Submit physical material pickup details (`REQUESTED`).

### Vendor Endpoints (`/api/v1/vendor/orders`)
- `GET /api/v1/vendor/orders` — List assigned vendor orders (`status`, `search`, `page`, `page_size`).
- `GET /api/v1/vendor/orders/{order_id}` — Order detail (`VendorOrderResponse`, redacts client pickup address/contact until `SCHEDULED`).
- `POST /api/v1/vendor/orders/{order_id}/start` — Start work (`IN_PROGRESS`).
- `POST /api/v1/vendor/orders/{order_id}/progress` — Update `progress_percentage` (0–100).
- `POST /api/v1/vendor/orders/{order_id}/milestones` — Create milestone.
- `PATCH /api/v1/vendor/orders/{order_id}/milestones/{milestone_id}` — Toggle milestone completion.
- `POST /api/v1/vendor/orders/{order_id}/submit` — Submit completed work (`SUBMITTED`).
- `POST /api/v1/vendor/orders/{order_id}/respond-revision` — Resume work from `REVISION_REQUESTED` → `IN_PROGRESS`.
- `POST /api/v1/vendor/orders/{order_id}/cancel-request` — Request cancellation.
- `POST /api/v1/vendor/orders/{order_id}/deadline-requests` — Request deadline extension (never silently mutates deadline).
- `POST /api/v1/vendor/orders/{order_id}/disputes` — Open dispute.

### Admin Endpoints (`/api/v1/admin/orders`)
- `GET /api/v1/admin/orders` — List all orders (`status`, `overdue`, `search`, `page`, `page_size`) + `AdminOrderStats`.
- `GET /api/v1/admin/orders/{order_id}` — Full inspection including `internal_notes` and dispute `admin_notes`.
- `POST /api/v1/admin/orders/{order_id}/status` — Manual status intervention (mandatory `reason` min 5 chars).
- `POST /api/v1/admin/orders/{order_id}/internal-notes` — Add private admin-only note.
- `POST /api/v1/admin/orders/{order_id}/cancellations/{request_id}/review` — Approve/reject cancellation request.
- `POST /api/v1/admin/orders/{order_id}/disputes/{dispute_id}/resolve` — Resolve dispute with optional `admin_notes` and `restore_order_status`.
- `POST /api/v1/admin/orders/{order_id}/deadline-requests/{change_id}/review` — Approve/reject deadline extension.
- `PUT /api/v1/admin/orders/{order_id}/logistics` — Update logistics status, assign handler, record proof refs & timestamps, sync order status.


## Phase 7 — Secure Chat & Private File Endpoints

All mutations require `X-CSRF-Token` and HttpOnly session cookies. Unauthorized orders/channels return `404`.

- `GET /api/v1/orders/{order_id}/conversations` — List authorized conversations (auto-bootstraps all 3 channels lazily).
- `GET /api/v1/conversations/{conversation_id}/messages` — Paginated message history (`page`, `page_size`).
- `POST /api/v1/conversations/{conversation_id}/messages` — Send validated message (rate-limited, blocks locked conversations for non-admins).
- `POST /api/v1/conversations/{conversation_id}/read` — Update authenticated user's read state.
- `POST /api/v1/conversations/{conversation_id}/files` — Upload private attachment (multipart: `file`, `category`, optional `message_id`; rate-limited).
- `GET /api/v1/conversations/{conversation_id}/files` — List attachment metadata (excludes `storage_key`).
- `GET /api/v1/order-files/{file_id}/download` — Authenticated private download gated by channel authorization and scan status.
- `POST /api/v1/admin/messages/{message_id}/moderate` — Admin moderation with mandatory reason (preserves immutable audit).
- `POST /api/v1/admin/conversations/{conversation_id}/lock` — Admin lock/unlock conversation.
- `GET /api/v1/admin/orders/{order_id}/chat-audit` — Admin-only chat and file audit trail.


## Writer Workload & Capacity Endpoints

- `GET /api/v1/vendor/orders/capacity` — Authenticated `VENDOR` live workload, active order count, max capacity (`3`), available slots, overdue count, upcoming deadlines, availability label, and acceptance status.
- `GET /api/v1/admin/orders/writers/{vendor_id}/capacity` — `ADMIN` inspection of a writer's workload and capacity (`404` if `vendor_id` does not exist).
- `POST /api/v1/admin/orders/writers/{vendor_id}/capacity-override-audit` — `ADMIN` + CSRF + mandatory min-10-char justification (`404` if `vendor_id` does not exist). **Audit-only:** records `ADMIN_CAPACITY_OVERRIDE_REQUEST_LOGGED` in `auth_audit_events` (`outcome="AUDIT_ONLY"`) and returns `status="audit_recorded_only"`, `override_executed=false`, `capacity_limit_enforced=true`. Does **not** bypass the hard 3-order limit.


## Phase 8 (Revised) — Manual Payments, Service Areas & Nearby Discovery

### Manual Payments (No Online Gateways)
- `GET /api/v1/client/payment-instructions` — Approved public UPI/bank instructions.
- `POST /api/v1/client/orders/{order_id}/payments` — Multipart manual submission + optional proof (rate-limited + CSRF; `503` if unconfigured).
- `GET /api/v1/client/orders/{order_id}/payments`, `GET /api/v1/client/payments`, `GET /api/v1/client/payments/{payment_id}`.
- `GET /api/v1/payments/{payment_id}/proof` — Private proof download (owning client or `ADMIN` only; `404` for vendors/outsiders).
- `GET|PUT /api/v1/admin/payment-settings` (`ADMIN` only + CSRF).
- `GET /api/v1/admin/payments`, `GET /api/v1/admin/payments/{payment_id}`.
- `POST /api/v1/admin/payments/{payment_id}/mark-under-review`, `.../approve`, `.../reject` (mandatory reason).

### Indore Service Areas & Nearby Discovery
- `GET /api/v1/service-areas/active`, `POST /api/v1/service-areas/validate`.
- `GET /api/v1/writers/nearby?lat=&lng=&area=&pin_code=` — Haversine nearby search (5→10→15 km strictly inside Indore, rate-limited).
- `GET|PUT /api/v1/vendor/profile/service-location` (`VENDOR` + CSRF).
- `GET|POST /api/v1/admin/service-areas`, `PATCH /api/v1/admin/service-areas/{area_id}`, `POST /api/v1/admin/orders/{order_id}/service-area-exception`, `GET /api/v1/admin/location-audit-events`.


## Phase 8 Revised — Remediation Details
- `PUT /api/v1/admin/payment-settings` now rejects incomplete enabled methods with `422`.
- `POST /api/v1/admin/orders/{order_id}/service-area-exception` now persists per-order exception state on `orders` and returns `status: "approved"`, `service_area_exception_approved: true`, `approved_at`.
- `POST /api/v1/service-areas/validate` accepts optional `order_id` and returns `exception_applied` when an approved per-order exception applies.
- `GET /api/v1/writers/nearby` returns `within_service_area: false` and `items: []` when GPS coordinates fall outside active Indore boundaries.


## Phase 8 Integration Correction — Quotation Location Fields
- `POST /api/v1/client/quotations` requires `service_address`, `service_city`, `service_state`, `service_pin_code` (optional `service_landmark`, paired `service_latitude`/`service_longitude`). Rejects out-of-area or invalid locations with `422`.
- `QuotationRequestResponse` exposes the saved location snapshot strictly to the owning client, selected vendor, and admins.
- `POST /api/v1/client/quotations/{request_id}/quotes/{quote_id}/accept` revalidates the stored location against active service areas before mutating quote/order state.


---

## Phase 9 — Accounting, Vendor Payouts & Manual Refunds

### Vendor (`VENDOR` only)
- `GET /api/v1/vendor/earnings` — Returns writer earnings summary (`total_earnings`, `pending_earnings`, `available_payout_balance`, `paid_earnings`), own private `payout_account`, and own `payouts` history.
- `PUT /api/v1/vendor/payout-account` *(CSRF required)* — Creates or updates the authenticated vendor's private UPI / bank transfer payout destination.

### Client (`CLIENT` only, own orders)
- `POST /api/v1/client/orders/{order_id}/refunds` *(CSRF required)* — Requests a full or partial manual refund against a verified (`SUCCEEDED`) payment. Rejects amounts exceeding the remaining refundable balance (`422`).
- `GET /api/v1/client/orders/{order_id}/refunds` — Lists refund requests for the authenticated client's own order (`404` on cross-user access).

### Admin (`ADMIN` only)
- `GET /api/v1/admin/finance/summary` — Returns verified revenue, platform commission revenue, client funds held, writer payable balance, total payouts, total refunds paid, pending refund requests, and global `ledger_balanced` reconciliation flag (`SUM(DEBIT) == SUM(CREDIT)`).
- `GET /api/v1/admin/finance/ledger` — Lists paginated immutable `JournalEntry` records with debit/credit `LedgerLine` items.
- `GET /api/v1/admin/finance/payouts` — Lists all recorded manual writer payouts.
- `POST /api/v1/admin/finance/payouts` *(CSRF required)* — Locks the writer's profile and payable ledger account, validates `amount <= available_payout_balance`, enforces unique UTR / `transaction_reference`, records the `PAID` payout, posts balanced double-entry journal, and writes a `FinancialAuditEvent`.
- `GET /api/v1/admin/finance/refunds` — Lists all client manual refund requests.
- `POST /api/v1/admin/finance/refunds/{refund_id}/approve` *(CSRF required)* — Moves a `REQUESTED` refund to `APPROVED` with a mandatory review reason.
- `POST /api/v1/admin/finance/refunds/{refund_id}/reject` *(CSRF required)* — Moves a `REQUESTED`/`APPROVED` refund to `REJECTED` with a mandatory review reason.
- `POST /api/v1/admin/finance/refunds/{refund_id}/mark-paid` *(CSRF required)* — Marks an `APPROVED` refund as `PAID` with a unique UTR / `transaction_reference`, posts the reversing double-entry journal, and writes a `FinancialAuditEvent`.
- `GET /api/v1/admin/finance/audit-events` — Returns recent immutable financial audit events.


### Phase 9 Remediation Endpoints & Response Fields
- `POST /api/v1/admin/finance/refunds/{refund_id}/verify-destination` *(ADMIN + CSRF)* — Verifies client refund destination ownership before approval/payout.
- `POST /api/v1/client/orders/{order_id}/refunds` now requires `destination_ownership_confirmed: true` and `destination_type` (`ORIGINAL_SOURCE` | `UPI` | `BANK_TRANSFER`) plus matching destination fields. Responses return masked fields only (`destination_upi_masked`, `destination_account_number_masked`, `destination_ifsc_masked`).
- `GET /api/v1/vendor/earnings` now includes `outstanding_recoverable_balance`, `recovered_from_future_earnings`, and `recovery_history`.
- `GET /api/v1/admin/finance/summary` now includes `writer_receivable_balance`, `writer_receivables`, and `recovery_history`.


---

## Phase 10 — Notifications & Operational APIs

### Notifications (Authenticated User Only)
- `GET /api/v1/notifications?page=1&page_size=20&unread_only=false` — Paginated notifications strictly scoped to the authenticated user.
- `GET /api/v1/notifications/unread-count` — Returns `{ unread_count }`.
- `POST /api/v1/notifications/{notification_id}/read` *(CSRF required)* — Idempotently marks a single owned notification as read (`404` on cross-user access).
- `POST /api/v1/notifications/read-all` *(CSRF required)* — Marks all unread notifications for the authenticated user as read.

### Admin Finance Writer Balance Selector
- `GET /api/v1/admin/finance/writer-balances?search=...` *(ADMIN only)* — Returns `vendor_profile_id`, `display_name`, `available_payable_balance`, and `outstanding_recoverable_balance`. Private payout account details (`upi_id`, `account_number`, `ifsc_code`) are excluded.


---

## Phase 12 — Admin Control Center & Platform Operations

All `/api/v1/admin/*` routes strictly require `ADMIN` role and double-submit CSRF on mutations.

- `GET /api/v1/admin/overview` — Live user, client/vendor, order, dispute, payment, refund, moderation, and recent admin activity counts.
- `GET /api/v1/admin/users?search=&role=&is_active=&page=&page_size=` — Paginated user directory with bulk role lookup.
- `PATCH /api/v1/admin/users/{user_id}/status` *(CSRF)* — Activate/suspend user with mandatory reason (self-deactivation blocked `400` and audited).
- `GET /api/v1/admin/clients?search=` — Client directory with profile completion and order counts.
- `POST /api/v1/admin/vendor-verifications/{vendor_id}/reinstate` *(CSRF)* — Reinstate a suspended vendor profile.
- `POST /api/v1/reports` *(Authenticated + CSRF)* — Submit a moderation report.
- `GET /api/v1/admin/moderation/reports?status=` — List moderation reports.
- `POST /api/v1/admin/moderation/reports/{report_id}/review` *(CSRF)* — Review/resolve/dismiss a report (supports non-destructive `HIDE_CONTENT` for portfolio items and media files).
- `GET /api/v1/announcements` — List active platform announcements.
- `POST /api/v1/admin/announcements` *(CSRF)* & `PATCH /api/v1/admin/announcements/{id}/toggle` *(CSRF)* — Publish and toggle announcements.
- `GET /api/v1/admin/settings` & `PUT /api/v1/admin/settings/{key}` *(CSRF)* — Allowlisted non-secret operational settings (`maintenance_mode`, `notifications_config`, `feature_flags`, `support_contact`).
- `GET /api/v1/admin/audit-logs?action=&entity_type=&limit=` — Read-only immutable admin audit trail.


---

## Phase 13 — Analytics, Reporting & Language-Based Writer Matching

### Analytics & Export APIs
- `GET /api/v1/analytics/admin/overview` *(ADMIN)* — Platform user, client/vendor, verification, order, and registration trends.
- `GET /api/v1/analytics/admin/orders` *(ADMIN)* — Order counts, category, language, and monthly trends.
- `GET /api/v1/analytics/admin/finance` *(ADMIN)* — GTV (distinct from Platform Commission Revenue), date-filtered `platform_commission_earned` (from immutable `JournalEntry`/`LedgerLine` on `PLATFORM_COMMISSION_REVENUE`, lifetime when no range is provided), `vendor_gross_earnings`, cumulative `vendor_net_payable` (`WRITER_PAYABLE:*` ledger balance), `payouts_completed` (`VendorPayout.status == PAID`), `pending_payouts` (`VendorPayout.status IN (ELIGIBLE, PROCESSING)` — never equated with `vendor_net_payable`), `refunds_paid`, date-filtered `payment_status_counts`, and monthly trends.
- `GET /api/v1/analytics/admin/languages` *(ADMIN)* — Hindi vs. English demand & completion breakdown (legacy NULL shown as `UNSPECIFIED`).
- `GET /api/v1/analytics/admin/clients` *(ADMIN)* — Client totals, active users, and monthly registration trends.
- `GET /api/v1/analytics/admin/vendors` *(ADMIN)* — Total, verified, and unverified vendor counts.
- `GET /api/v1/analytics/client/overview` *(CLIENT, own data only)* — Orders, spending, average order value, date-filtered `pending_payments` and `refunds_paid`, category/language/monthly breakdowns.
- `GET /api/v1/analytics/client/orders` *(CLIENT, own data only)* — Order status, category, and language breakdowns.
- `GET /api/v1/analytics/client/spending` *(CLIENT, own data only)* — Total spending, average order value, date-filtered `pending_payments` and `refunds_paid`, and monthly spending.
- `GET /api/v1/analytics/vendor/overview` *(VENDOR, own data only)* — Orders, gross value, commission deducted, net earnings, date-filtered `payouts_completed`, completion rate, category/language/monthly breakdowns.
- `GET /api/v1/analytics/vendor/orders` *(VENDOR, own data only)* — Order counts, category, and completed language breakdowns.
- `GET /api/v1/analytics/vendor/earnings` *(VENDOR, own data only)* — Gross value, commission deducted, net earnings, payouts, and monthly earnings.
- `GET /api/v1/analytics/vendor/performance` *(VENDOR, own data only)* — Completion rate, order status breakdown, and language completion summary.
- `GET /api/v1/analytics/reports/export?report_type=orders|finance|languages&format=csv|xlsx|pdf&start_date=&end_date=` *(Role-scoped)* — Pure-stdlib CSV, XLSX, and PDF exports matching analytics figures with safe filenames and `5000`-row cap.


---

## Phase 14 — Verified Reviews & Ratings

- `POST /api/v1/orders/{order_id}/review` *(CLIENT, CSRF)* — Submit one verified review (`rating` 1–5, optional plain-text `comment` ≤ 2000 chars) on an owned `COMPLETED` order (`409` on non-completed or duplicate).
- `PATCH /api/v1/orders/{order_id}/review` *(CLIENT, CSRF)* — Edit existing review within **7 days** of creation (original client only; `409` after window expires).
- `GET /api/v1/orders/{order_id}/review` *(CLIENT/VENDOR/ADMIN authorized for order)* — Fetch order-scoped review detail including `can_edit` and `edit_window_ends_at`.
- `GET /api/v1/writers/{vendor_id}/reviews?page=1&page_size=10` *(Public)* — Paginated non-hidden reviews with anonymized reviewer display label and bulk-aggregated `{ average_rating, review_count }` (zero client PII).
- `POST /api/v1/vendor/reviews/{review_id}/reply` *(VENDOR, CSRF)* — Single public reply by the reviewed vendor (`409` if already replied).
- `GET /api/v1/admin/reviews?hidden_only=false` *(ADMIN)* — List reviews for administrative moderation.
- `POST /api/v1/admin/reviews/{review_id}/moderate` *(ADMIN, CSRF)* — Hide or restore a review with mandatory `reason` (writes Phase 12 `AdminAuditEvent`).
- `POST /api/v1/reports` now accepts `entity_type: "ORDER_REVIEW"`; resolving with `action_taken: "HIDE_CONTENT"` hides the review non-destructively.
- `GET /api/v1/writers` and `GET /api/v1/writers/{vendor_id}` now include optional `average_rating` (`float | null`) and `review_count` (`int`) computed via one bulk `GROUP BY` query.
