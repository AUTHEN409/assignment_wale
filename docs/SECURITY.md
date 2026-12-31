# Security Baseline (Phase 1)

## Implemented Controls

1. **Environment-Only Configuration:** All backend and frontend settings load from environment variables. No hardcoded passwords, tokens, keys, or database credentials exist in the codebase.
2. **Secret Isolation:** Backend secrets stay strictly in `backend/`. Frontend exposes only `NEXT_PUBLIC_*` non-secret URLs and app labels.
3. **Strict CORS Allowlist:** FastAPI `CORSMiddleware` accepts explicit origins from `CORS_ALLOWED_ORIGINS`. Wildcard (`*`) is explicitly rejected when `APP_ENV=production`.
4. **Defensive HTTP Headers:**
   - Backend middleware attaches `X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `Strict-Transport-Security` (in production).
   - Frontend `next.config.ts` applies `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and sets `poweredByHeader: false`.
5. **Safe Error Handling:** Global FastAPI exception handlers return a standardized `ErrorResponse` JSON envelope with `request_id` without leaking stack traces, exception class names, or internal secrets.
6. **Input Validation:** Pydantic v2 validates all configuration and API payloads.
7. **Health Endpoint Hygiene:** `GET /api/v1/health` returns only safe availability metadata and a boolean/status indicator for DB configuration — never `DATABASE_URL` or credentials.
8. **OpenAPI Lockdown in Production:** `/docs`, `/redoc`, and `/openapi.json` are automatically disabled when `APP_ENV=production`.
9. **Container Hardening:** `backend/Dockerfile` uses a multi-stage build and runs as non-root user `appuser` (UID `10001`).
10. **No Fake Authentication:** `/login` and `/register` are clearly labeled UI-only placeholders with disabled submit actions. Real authentication, password hashing, session/JWT handling, and RBAC will be implemented cleanly in a dedicated future phase.
11. **Git Hygiene:** `.gitignore` excludes `.env*`, private keys, virtualenvs, `node_modules`, build outputs, caches, and local databases.

## Deferred Security Controls (Future Phases)

- **Distributed Rate Limiting (Production Requirement):** The Phase 2 in-memory `SlidingWindowRateLimiter` (`backend/app/core/rate_limit.py`) is suitable only for local development and single-worker deployments. It is **not shared** across multiple ECS Fargate tasks or workers. Production horizontal scaling requires a distributed backend such as **Redis** or **AWS WAF** rate-based rules.
- MFA and WebAuthn/passkeys
- Database row-level / query-level authorization checks for marketplace entities
- Signed S3 upload/download URLs with KMS encryption and MIME/size validation
- AWS WAF, VPC private subnets, RDS encryption at rest, and Secrets Manager rotation


---

## Phase 3 Security Controls

- **Strict Role & Ownership Enforcement:** `CLIENT` cannot access `/vendor/profile*`; `VENDOR` cannot access `/client/profile*`; all education/portfolio/sample/media routes check `vendor_profile_id` or `owner_user_id` to prevent IDOR.
- **Anti-Mass-Assignment:** `status`, `verified_at`, `suspended_at`, `rejection_reason`, `user_id`, and `completion_percentage` are excluded from client/vendor Pydantic input schemas.
- **Upload Hardening:** Extension + MIME allowlist, magic-byte validation, configurable size limits, sanitized filenames, UUID storage keys, path-traversal guard, rate limiting, and `X-Content-Type-Options: nosniff` on downloads.
- **Private Media Access:** `PRIVATE` files return `403` to any user other than the owner or `ADMIN`.
- **Verification Governance:** Only `ADMIN` can approve, reject (mandatory reason), or suspend (mandatory reason); all transitions are recorded in `vendor_verification_logs`; suspended vendors are blocked from profile edits and resubmissions (`403`).


---

## Phase 4 Security Controls

- **Public/Private Schema Separation:** Public writer responses never expose `user_id`, email, phone, rejection notes, or verification audit logs.
- **Discovery Exclusion:** Hidden (`is_publicly_visible=False`) and `SUSPENDED` vendors are strictly excluded from listing, detail, and public media endpoints (`404`).
- **Public Media Guard:** `GET /api/v1/writers/media/{media_id}` rejects `PRIVATE` files, soft-deleted files, and files owned by hidden/suspended vendors (`404`), serving valid files with `X-Content-Type-Options: nosniff`.
- **Visibility Governance:** Only owning `VENDOR` can update `/vendor/profile/visibility` (CSRF + ownership checks on every item override); verification status remains strictly `ADMIN`-controlled.
- **Abuse Protection:** Public discovery endpoints enforce IP rate limiting (`RATE_LIMIT_PUBLIC_DISCOVERY_MAX`, default `60/60s`) and strict pagination bounds (`page_size <= 48`).


---

## Phase 5 Security Controls

- **Server-Side Pricing Authority:** All estimates and quotations are calculated strictly on the backend using `Decimal` arithmetic (`ROUND_HALF_UP`). Frontend prices are never accepted.
- **Immutable Snapshots:** Updating vendor pricing or admin commission policies never modifies previously issued or accepted `quotations`.
- **Ownership & RBAC Isolation:** Vendors can only manage their own pricing and incoming requests; clients can only inspect/accept/reject their own requests; only `ADMIN` can edit platform pricing policies or service categories.
- **Row-Locked State Transitions:** Accepting/rejecting/revising quotes acquires `SELECT ... FOR UPDATE` on PostgreSQL, preventing double-accept races and rejecting expired, superseded, rejected, or cancelled quotes (`409`).
- **Idempotency & Rate Limiting:** `idempotency_key` prevents duplicate quotation submissions; rate limits protect `/pricing/estimate` and `/client/quotations`.
- **Auditability:** All admin pricing/category changes write to `pricing_audit_logs`; all quote state transitions write to `quotation_status_history`.


## Phase 6 — Order Management Security Controls

- **Idempotent order creation**: DB-level `UNIQUE` constraints on `accepted_quotation_id`, `quotation_request_id`, `order_number`, and `conversation_reference_id`, plus savepoint handling for `IntegrityError` races.
- **Immutable financial snapshot**: `agreed_amount`, `platform_commission_amount`, `writer_expected_earnings`, and `pricing_snapshot` are copied from the accepted quotation at creation and never editable by clients or vendors.
- **Centralized state machine**: All transitions checked server-side against `ALLOWED_TRANSITIONS[actor_role][current_status]`; invalid transitions fail with `409 Conflict`.
- **Object-level authorization (IDOR prevention)**: Client/vendor order queries filter by authenticated owner (`404` returned for unauthorized UUIDs). Admin endpoints enforce `require_roles("ADMIN")` (`403` for non-admins).
- **Private data segregation**: `order_internal_notes` and `OrderDispute.admin_notes` are omitted from client/vendor Pydantic response schemas.
- **Logistics PII redaction**: Client pickup address and contact phone are redacted from vendor responses until logistics status reaches active physical handling (`SCHEDULED` onward).
- **CSRF & cookie security**: All state-changing endpoints enforce double-submit `X-CSRF-Token` verification via `verify_csrf_token`.
- **Audit immutability**: Every status change and logistics update appends to append-only history tables (`order_status_history`, `order_logistics_history`).


## Phase 7 — Chat & File Security Controls

- **Channel isolation**: `CLIENT` cannot access `ADMIN_VENDOR`; `VENDOR` cannot access `ADMIN_CLIENT`; outsiders receive `404` on all order/conversation/file UUIDs.
- **Impersonation prevention**: `sender_user_id` and `sender_role` are derived solely from server-side session context.
- **Internal notes segregation**: `order_internal_notes` are never exposed through any chat API.
- **File validation**: Allowlist (`.pdf`, `.txt`, `.docx`, `.png`, `.jpg`, `.jpeg`, `.webp`) enforced by extension + MIME + magic-byte signature + size cap (`MAX_ORDER_ATTACHMENT_BYTES`).
- **Path traversal & enumeration prevention**: Filename sanitization, UUID-based `storage_key` (never returned in API), and `LocalStorageBackend._resolve_key()` root containment check.
- **Honest malware scanning gate**: Unscanned files remain `PENDING_SCAN` (`scan_engine="unconfigured"`) and downloads are blocked (`403`) unless `CLEAN` (or explicit non-production dev opt-in).
- **Safe download headers**: `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`.
- **Rate limiting**: Sliding-window limits on `chat_send` and `order_upload` (in-memory for dev/test; use Redis/AWS WAF across multiple ECS tasks).


## Phase 7 Security Remediation (Read State, Versioning & Orphan Cleanup)
- **Read-state cross-conversation guard:** `mark_conversation_read` rejects nonexistent or cross-conversation `last_read_message_id` with `400 Bad Request` without modifying read state.
- **Concurrent file versioning:** Parent `orders` row lock (`FOR UPDATE` on PostgreSQL only) + DB `UNIQUE` constraint `uq_order_files_order_cat_name_version` prevent duplicate logical version allocation.
- **Storage/DB atomicity:** Newly saved UUID storage objects are cleaned up best-effort on DB failure; existing file objects are never deleted. Audit creation remains inside the same DB transaction.
- **Live infra caveats:** PostgreSQL row locking, ClamAV (`clamd`) scanning, and AWS S3 storage remain unverified locally.


## Phase 8 (Revised) — Manual Payment & Location Security Controls

- **Admin-only payment approval:** Clients/vendors cannot approve payments; uploading proof never marks an order paid.
- **Proof privacy:** Receipt proofs use private UUID storage keys (never returned) and allow downloads strictly by owning client or `ADMIN` (`404` for vendors/outsiders).
- **Orphan proof cleanup:** If DB save fails after saving proof, newly uploaded proof is deleted best-effort.
- **Location privacy:** Browser geolocation is opt-in only, never persisted, never logged unnecessarily, and raw writer lat/lng are never returned in public nearby search responses.
- **Backend service-area authority:** Indore eligibility is validated server-side against `service_areas`; admin changes and exceptions are audited in `location_audit_events`.


## Phase 8 Revised — Final Remediation Security Controls
- Incomplete payment instructions are rejected at admin save time (`422`) and never exposed to clients.
- Per-order service-area exceptions require `ADMIN` role, CSRF, and mandatory reason, and never create a global bypass.
- Out-of-boundary GPS coordinates never return nearby Indore writers.
- Once a manual payment reaches `SUCCEEDED`, subsequent rejection/downgrade attempts fail with `409 Conflict`.


## Phase 8 Integration Correction — Location Privacy & Atomicity
- Client-supplied `service_area_id` is ignored/not accepted on `QuotationRequestCreate`; `service_area_id` is always derived server-side from `validate_service_location(...)`.
- Coordinate pairs must be supplied together and stay within valid lat/lng bounds.
- Disabling a service area between quotation creation and acceptance blocks order creation cleanly without mutating quotation state.
- Public marketplace endpoints never expose client service addresses or coordinates.


---

## Phase 9 — Financial & Accounting Security Controls

- **No Automatic Money Movement**: No Razorpay, Stripe, online gateways, or automated bank transfers. Payments, writer payouts, and refunds are strictly manually verified and recorded by `ADMIN`.
- **Double-Entry Immutability**: Posted `journal_entries` and `ledger_lines` are append-only. All calculations use `Decimal` / `Numeric(12, 2)`. Every entry verifies `SUM(DEBIT) == SUM(CREDIT)` and idempotency via unique `idempotency_key`.
- **Snapshot Integrity**: Order completion recognizes commission and writer payable strictly from the immutable order snapshot (`platform_commission_amount`, `writer_expected_earnings`), unaffected by later policy edits.
- **Authorization & Privacy**:
  - `/admin/finance/*` requires `ADMIN`.
  - `/vendor/earnings` and `/vendor/payout-account` require `VENDOR` and are strictly scoped to the authenticated writer.
  - `/client/orders/{order_id}/refunds` requires `CLIENT` and returns `404` on cross-user access.
  - All state-changing financial endpoints enforce double-submit CSRF tokens.
- **Concurrency & Duplicate Protection**: Unique UTR / `transaction_reference` constraints on `vendor_payouts` and `manual_refunds`, `CHECK (amount > 0)` constraints, and PostgreSQL `SELECT ... FOR UPDATE` row locking on writer profiles, ledger accounts, and refunds.


### Phase 9 Remediation Security Controls
- **No Hidden Negative Balances**: `WRITER_PAYABLE` is floored at `0.00` during refund reversals; any already-paid excess is explicitly booked to `WRITER_RECEIVABLE:{vendor_id}` (`ASSET`) and transparently surfaced on both `/vendor/earnings` and `/admin/finance`.
- **Masked Refund Destinations**: Raw UPI IDs, bank account numbers, and IFSC codes are never returned in API responses or written to audit logs. Only masked values (`cl***@okaxis`, `********9012`, `HDFC*******`) are exposed to the owning client (`404` for other clients, `403` for writers) and authorized admins.
- **Sequential Refund Gates**: `verify-destination` → `approve` → `mark-paid` (with unique UTR). Skipping any gate returns `409 Conflict`.


---

## Phase 10 — Notification & Financial Rate-Limit Controls
- **Notification Privacy & Isolation**: Notifications are strictly scoped to `user_id` (`404` on cross-user access), exclude private chat message text, and never store passwords, tokens, raw bank numbers, UPI IDs, or IFSC codes. All read mutations require double-submit CSRF tokens.
- **Financial Endpoint Rate Limiting**:
  - `PUT /api/v1/vendor/payout-account`: `10` requests / `300s` per user
  - `POST /api/v1/client/orders/{order_id}/refunds`: `10` requests / `300s` per user
  - `POST /api/v1/admin/finance/payouts`: `20` requests / `60s` per admin user
- **Writer Balance Listing Privacy**: `GET /api/v1/admin/finance/writer-balances` requires `ADMIN` and intentionally omits private vendor payout account fields.


---

## Phase 11 — Production Hardening Security Controls
- **Private S3 + KMS:** `S3StorageBackend` enforces `aws:kms` (or `AES256` fallback), blocks path traversal, uses IAM roles (no static keys), and supports short-lived presigned downloads. Terraform enforces `block_public_*`, TLS-only bucket policy, and least-privilege task IAM.
- **ClamAV Pre-Save Rejection:** `upload_conversation_file()` blocks `INFECTED` uploads with HTTP `422` **before** persisting bytes to storage and writes `FILE_UPLOAD_BLOCKED_INFECTED` to chat audit logs. Unconfigured scanners return `PENDING_SCAN` (never `CLEAN`).
- **Distributed Rate Limiting:** `RedisSlidingWindowRateLimiter` defaults to **fail-closed (`HTTP 503`)** when Redis is unreachable, preventing rate-limit bypass during Redis outages.
- **Database & Network Isolation:** RDS PostgreSQL (`5432`) and ElastiCache Redis (`6379`) accept ingress solely from the ECS task security group; encryption at rest and in transit enabled in Terraform.


### Centralized Malware Scanning Policy (All Uploads)
- Every upload route (`chat.py`, `client_profile.py`, `vendor_profile.py`, `media.py`, `manual_payments.py`) now enforces `scan_upload_or_reject()` before `storage.save()`.
- `INFECTED` returns HTTP `422`; `SCAN_FAILED` returns HTTP `503`; `PENDING_SCAN` is rejected with HTTP `503` in production or whenever `MALWARE_SCAN_ENABLED=true`.
- `ClamAVSocketScanner` reads fragmented TCP responses up to `64 KB` until NUL/newline terminator; incomplete/interrupted responses never classify as `CLEAN`.


---

## Phase 12 — Admin Control Center Security Controls
- **Self-Lockout Prevention:** Admins cannot remove their own `ADMIN` role (`portals.py`) or deactivate their own account (`admin_ops.py`, HTTP `400` + `USER_SELF_DEACTIVATE_BLOCKED` audit event).
- **Non-Secret Settings Allowlist:** `PUT /api/v1/admin/settings/{key}` accepts only `maintenance_mode`, `notifications_config`, `feature_flags`, and `support_contact` — secrets, credentials, and env vars are rejected with HTTP `422`.
- **Immutable Audit Trail:** `admin_audit_events` exposes read-only `GET /api/v1/admin/audit-logs` with zero edit/delete endpoints.
- **Non-Destructive Moderation:** `HIDE_CONTENT` toggles visibility to `PRIVATE` rather than hard-deleting user-generated records.


### Phase 12 Targeted Security Corrections
- **Announcement Audience Isolation:** `GET /api/v1/announcements` uses `get_optional_auth_context()`: unauthenticated visitors receive `ALL` only; `CLIENT` receives `ALL`/`CLIENTS`; `VENDOR` receives `ALL`/`VENDORS`; `ADMIN` receives all active announcements. Inactive announcements are never exposed publicly.
- **Last-Admin Lockout Protection:** `PATCH /api/v1/admin/users/{user_id}/status` blocks self-deactivation (`400`) and locks active `ADMIN` rows (`SELECT ... FOR UPDATE` on PostgreSQL) to reject suspending the last active administrator (`409` + `LAST_ADMIN_DEACTIVATE_BLOCKED` audit event).
- **ORM-Level Audit Log Append-Only Enforcement:** SQLAlchemy `before_update` and `before_delete` listeners on `AdminAuditEvent` raise `ValueError` on attempted ORM modification/deletion (works on both PostgreSQL and SQLite). This is application/ORM-level protection — not cryptographic or DB-superuser-proof immutability.
- **Strict Validation:** `ModerationReportReviewRequest.action_taken` restricted to `Literal["NO_ACTION", "HIDE_CONTENT", "WARN_USER", "SUSPEND_USER"] | None`. `PlatformSettingUpdateRequest.value_json` rejects secret-like keys (`password`, `secret`, `token`, `api_key`, `credential`, `private_key`).


---

## Phase 13 — Analytics RBAC & Language Eligibility Controls
- **Role-Scoped Analytics & Exports:** All `/analytics/admin/*` endpoints require `ADMIN`. Client and vendor analytics/exports derive identity strictly from authenticated session context — never from request parameters.
- **Server-Side Language Matching:** `ensure_vendor_language_eligibility()` enforces `HINDI` / `ENGLISH` matching on both quotation request creation **and** quotation acceptance inside the transaction (`409 Conflict` on mismatch or unconfigured writer; `422` on unsupported language).
- **Safe Exports:** CSV/XLSX/PDF downloads enforce role scoping, safe filenames, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, and `5000`-row cap.


---

## Phase 14 — Reviews, Moderation & Landing Page Security Controls
- **Verified-Order Integrity:** Only the owning `CLIENT` of a `COMPLETED` order may submit a review (`UNIQUE(order_id)` + DB `CHECK rating BETWEEN 1 AND 5`). `vendor_profile_id` and `client_user_id` are derived server-side from the `Order`.
- **7-Day Edit Window:** `PATCH /api/v1/orders/{order_id}/review` enforces ownership and rejects edits after 7 days from creation (`409 Conflict`).
- **Plain-Text Content Safety:** Comments and vendor replies are rendered strictly as plain React text (never `dangerouslySetInnerHTML`) with a `2000`-char cap.
- **Reviewer Privacy:** Public review endpoints expose only anonymized labels (first name + last initial, or `"Verified Client"`) — never email, phone, address, or `user_id`.
- **Non-Destructive Moderation & Audit:** Review hide/restore actions require `ADMIN`, CSRF, and mandatory reason, recording Phase 12 `AdminAuditEvent` entries (`REVIEW_HIDDEN` / `REVIEW_RESTORED`) and excluding hidden reviews from public lists and average calculations.


---

## Phase 15 — Task 1: Database Security Validation
- **Zero Hardcoded DB Credentials:** `DATABASE_URL` loads strictly from environment / AWS Secrets Manager. `GET /api/v1/health` returns only `database_configured` and `database_status="configured_not_checked"`.
- **Safe Parameterization:** Audit confirmed zero raw string-interpolated SQL in `backend/app/`; all queries use SQLAlchemy 2.x ORM / parameterized constructs.
- **Transaction Safety:** `get_db()` explicitly calls `session.rollback()` on unhandled exceptions before returning pooled connections.
- **Production Requirements (Manual Staging Step):** Enforce `sslmode=require` on RDS PostgreSQL connections, run the app with a least-privilege DB role (separate from migration DDL role), keep `DB_ECHO=false`, and validate live `TEST_POSTGRES_URL` before launch.


---

## Phase 15 — Task 2: Redis & Background Infrastructure Security Controls
- **Redis Scope:** Redis is used **strictly** for distributed sliding-window rate limiting (`RedisSlidingWindowRateLimiter`). No sensitive business data (financial balances, RBAC roles, orders, payments) is cached in Redis.
- **Fail-Closed Default:** `RATE_LIMIT_FAIL_CLOSED=true` (default) returns HTTP `503` across auth, financial, media, and public discovery rate-limited endpoints when Redis is unreachable — preventing unlimited bypass during outages. `RATE_LIMIT_FAIL_CLOSED=false` explicitly falls back to single-process memory.
- **Bounded Timeouts & Lifecycle:** Client initialization is thread-safe (`threading.Lock`) with `socket_timeout=2.0`, `socket_connect_timeout=2.0`, `retry_on_timeout=False`, `socket_keepalive=True`, and `health_check_interval=30`. `lifespan()` calls `rate_limiter.close()` on shutdown.
- **Error Hygiene:** Redis failures emit structured events (`redis_rate_limiter_error`, `redis_ping_failed`) without logging `REDIS_URL`, passwords, or raw socket exceptions.
- **Background Jobs Status:** No durable job broker (Celery/RQ/SQS) or in-memory `BackgroundTasks` queue is currently used; post-commit emails run synchronously with non-blocking error handling. Durable retry queues are deferred until email/job volume justifies a PostgreSQL outbox or SQS worker.
- **Production Requirements (Manual Staging Step):** Use `rediss://` (TLS + AUTH token) inside private VPC subnets (never publicly exposed), configure AWS ElastiCache security groups strictly to ECS tasks, and run `pytest tests/test_phase15_redis_integration.py -v` with `TEST_REDIS_URL` before launch.


---

## Phase 15 — Task 3: AWS S3 & ClamAV Security Controls
- **Private Bucket & IAM Least Privilege:** S3 buckets must block all public access (`BlockPublicAcls`, `IgnorePublicAcls`, `BlockPublicPolicy`, `RestrictPublicBuckets`), enforce TLS-only bucket policies (`aws:SecureTransport=false` denied), encrypt at rest with KMS CMK (or `AES256`), and grant ECS task roles only `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject` scoped to the bucket prefix plus `kms:GenerateDataKey` / `kms:Decrypt` on the CMK. No static AWS keys in code.
- **Bounded S3 Timeouts & Safe Errors:** `S3StorageBackend` configures `botocore.config.Config(connect_timeout=5, read_timeout=15, retries={"max_attempts": 2, "mode": "standard"})`. All S3 operations (`save`, `read`, `delete`, `generate_presigned_download_url`) catch SDK errors and return safe HTTP `503`/`404` responses without exposing credentials or internal stack traces.
- **Object Key & Presign Hardening:** `_validate_key()` blocks leading-slash normalization tricks, `..`, backslashes, null bytes (`\x00`), and ASCII control characters. Presigned URL TTL is strictly clamped to `30..3600` seconds with sanitized `Content-Disposition: attachment`.
- **Scan-Before-Save Verified (5/5 Upload Endpoints):** `chat.py`, `client_profile.py`, `vendor_profile.py`, `media.py`, and `manual_payments.py` all invoke `scan_upload_or_reject()` **after** validation (empty check, size cap, MIME allowlist, extension match, magic bytes) and **before** `storage.save()`.
- **ClamAV Fail-Closed & Detail Hygiene:** Unreachable, timed-out, malformed, or incomplete scanner responses return generic `"Scanner unreachable or timed out."` (`SCAN_FAILED` → HTTP `503`), never leaking host/IP/port. Infected uploads return HTTP `422`. Production rejects unconfigured scanners with HTTP `503`.
- **Live Validation Status:** Live AWS S3 and ClamAV tests (`test_phase15_s3_clamav_integration.py`) are honestly skipped locally until `TEST_S3_BUCKET` and `TEST_CLAMAV_HOST` are provisioned in staging.


---

## Phase 15 — Task 4: Terraform & AWS Infrastructure Security Controls
- **Private Isolation Verified (Static IaC):** `aws_db_instance.postgres` (`publicly_accessible = false`), `aws_elasticache_replication_group.redis` (private subnets + `at_rest_encryption_enabled = true` + `transit_encryption_enabled = true`), and new `aws_security_group.clamav` (TCP `3310` restricted solely to `aws_security_group.ecs.id`). Zero SSH (`22`) ingress rules exist.
- **Public Routing & S3 Governance:** Added `aws_route_table.public` + subnet associations for the IGW, `aws_s3_bucket_ownership_controls` (`BucketOwnerEnforced`), and `aws_s3_bucket_lifecycle_configuration` (abort incomplete multipart uploads after 7 days; expire noncurrent versions after 90 days).
- **IAM & Secrets Least Privilege:** Added `kms:Decrypt` scoped to `aws_kms_key.data.arn` on `ecs_secrets_read` so ECS execution can decrypt CMK-encrypted Secrets Manager entries. Added `AWS_REGION` and container `healthCheck` to the ECS task definition.
- **Remote State Requirement:** Documented encrypted S3 remote backend template in `versions.tf` (`encrypt = true`, `use_lockfile = true`). Real `terraform init` / `validate` / `plan` remain externally blocked until `terraform` CLI and AWS credentials are available.


---

## Phase 15 — Task 5: Comprehensive Security Audit & Hardening
- **AST CSRF Audit:** Confirmed 100% of authenticated state-changing endpoints enforce `verify_csrf_token`; only the 9 intentional unauthenticated/pre-session/read-only-POST routes omit it (`register`, `login`, `verify-email`, `resend-verification`, `forgot-password`, `reset-password`, `oauth/google/callback` [signed `state` cookie], `service-areas/validate`, `pricing/estimate`).
- **Dangerous Pattern Scan:** Zero occurrences of `dangerouslySetInnerHTML`, `innerHTML`, `eval()`, `pickle`, `yaml.load`, `shell=True`, `verify=False`, `localStorage`, `sessionStorage`, or static `AKIA*` AWS keys across `backend/app/` and `frontend/src/`.
- **Hardening Implemented:**
  - `X-Request-ID` sanitized against `^[A-Za-z0-9._-]{1,64}$` in `backend/app/core/security.py` (invalid client values replaced with fresh UUIDv4).
  - Added `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` on `/api/*` responses and `Cross-Origin-Opener-Policy: same-origin` / `Cross-Origin-Resource-Policy: same-site` on both backend and `frontend/next.config.ts`.
  - Added fail-fast `_validate_production_settings()` inside `create_app()` rejecting `APP_DEBUG=true`, `FILE_ALLOW_UNSCANNED_DOWNLOADS=true`, missing/short `JWT_SECRET_KEY`, missing `DATABASE_URL`, or wildcard `*` CORS when `APP_ENV=production`.
- **Dependency Audit Findings:**
  - `npm audit`: `5` total (`next` moderate direct, `postcss` high transitive, `vitest` critical dev-only, `tinypool` critical dev-only, `@vitest/mocker` moderate dev-only) — deferred from blind major-version upgrades to avoid breaking Next.js 15 / Vitest 3.
  - `pip-audit`: not installed locally (key security packages verified current: `argon2-cffi 25.1.0`, `cryptography 51.0.1`, `PyJWT 2.15.1`, `fastapi 0.170.3`, `starlette 1.11.2`).
