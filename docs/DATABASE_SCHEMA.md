# Database Schema Documentation (Phase 2)

**Primary Database:** Single PostgreSQL database managed via SQLAlchemy 2.x and Alembic.
**Initial Migration:** `backend/alembic/versions/0001_phase2_auth_and_rbac.py`

## Tables

| Table | Purpose | Key Constraints & Indexes |
| --- | --- | --- |
| `users` | Core account identity, Argon2id hash, verification, onboarding, lockout state | UUID PK, unique normalized `email` (`ix_users_email`), UTC timestamps |
| `user_roles` | Role assignments (`CLIENT`, `VENDOR`, `ADMIN`) + nullable `admin_subrole` | UUID PK, FK `users.id` (CASCADE), unique `(user_id, role)`, index on `role` |
| `auth_sessions` | Server-side login sessions with revocation metadata | UUID PK, FK `users.id` (CASCADE), index on `user_id`, `expires_at` |
| `refresh_tokens` | SHA-256 hashed refresh tokens with rotation family tracking | UUID PK, FK `auth_sessions.id`, FK `users.id`, unique `token_hash`, index on `family_id` |
| `email_verification_tokens` | Single-use expiring email verification tokens (SHA-256 hashed) | UUID PK, FK `users.id`, unique `token_hash`, index on `expires_at` |
| `password_reset_tokens` | Single-use expiring password reset tokens (SHA-256 hashed) | UUID PK, FK `users.id`, unique `token_hash`, index on `expires_at` |
| `oauth_accounts` | Linked external OAuth identities (e.g., Google `sub`) | UUID PK, FK `users.id`, unique `(provider, provider_subject)` |
| `auth_audit_events` | Immutable sanitized auth/RBAC audit log (no secrets/tokens) | UUID PK, nullable FK `users.id` (SET NULL), indexes on `user_id`, `event_type`, `created_at` |

## Applying Migrations to PostgreSQL

```powershell
cd backend
# Ensure DATABASE_URL is set in backend/.env:
# DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<db_name>
alembic upgrade head
```

To verify migration status or roll back one revision:

```powershell
alembic current
alembic downgrade -1
```

> **Note:** Automated tests run the exact same SQLAlchemy metadata against an isolated in-memory SQLite database because no live PostgreSQL instance is installed in this local environment.


## Phase 3 Tables (`0002_phase3_profiles_media_verification.py`)

Revises: `0001_phase2_auth_and_rbac`

| Table | Purpose | Key Constraints & Indexes |
| --- | --- | --- |
| `media_files` | Uploaded file metadata & external storage key (no bytes in DB) | UUID PK, FK `users.id`, unique `storage_key`, indexes on `owner_user_id`, `purpose` |
| `client_profiles` | Private client profile (1:1 with `users`) | UUID PK, unique FK `users.id`, nullable FK `media_files.id` |
| `vendor_profiles` | Vendor identity, experience, preferences, availability, verification status | UUID PK, unique FK `users.id`, nullable FK `media_files.id`, index on `status` |
| `vendor_educations` | Vendor academic qualifications | UUID PK, FK `vendor_profiles.id` (CASCADE) |
| `vendor_subjects` | Configurable subject expertise tags | UUID PK, FK `vendor_profiles.id`, unique `(vendor_profile_id, subject)` |
| `vendor_languages` | Languages & proficiency levels | UUID PK, FK `vendor_profiles.id`, unique `(vendor_profile_id, language)` |
| `vendor_portfolio_items` | Portfolio entries linked to media metadata | UUID PK, FK `vendor_profiles.id`, nullable FK `media_files.id` |
| `vendor_samples` | Handwriting / digital work samples | UUID PK, FK `vendor_profiles.id`, nullable FK `media_files.id` |
| `vendor_verification_logs` | Immutable audit trail for verification actions | UUID PK, FK `vendor_profiles.id`, nullable FK `users.id`, indexes on `vendor_profile_id`, `reviewer_user_id`, `created_at` |


## Phase 4 Migration (`0003_phase4_marketplace_visibility.py`)

Revises: `0002_phase3_profiles_media`

- Added `vendor_profiles.is_publicly_visible` (`Boolean`, default `true`).
- Added `vendor_profiles.public_sections` (`JSON`, default all 9 sections `true`).
- Added composite index `ix_vendor_profiles_public_discovery (is_publicly_visible, status, is_available)`.
- Added indexes `ix_vendor_subjects_subject` and `ix_vendor_languages_language`.


## Phase 5 Tables (`0004_phase5_pricing_and_quotations.py`)

Revises: `0003_phase4_marketplace`

| Table | Purpose | Key Constraints & Indexes |
| --- | --- | --- |
| `service_categories` | Approved academic service types & allowed pricing models | UUID PK, unique `slug`, unique `name`, index on `is_active` |
| `platform_pricing_policies` | Platform price bounds, commission rates, surcharge caps by `policy_scope` | UUID PK, unique `policy_scope`, CHECK constraints on bounds |
| `pricing_audit_logs` | Immutable audit trail for admin pricing & category changes | UUID PK, nullable FK `users.id`, indexes on `entity_type`, `created_at` |
| `vendor_service_pricings` | Writer-specific service rates & surcharge rules | UUID PK, unique `(vendor_profile_id, service_category_id, work_mode)`, non-negative CHECK constraints |
| `quotation_requests` | Client quote requests with `idempotency_key` & estimate snapshot | UUID PK, FKs to `users`, `vendor_profiles`, `service_categories`, unique `idempotency_key` |
| `quotations` | Immutable versioned quotes with exact Decimal financial breakdown | UUID PK, unique `(quotation_request_id, version_number)`, CHECK non-negative totals |
| `quotation_status_history` | Immutable status transition trail for requests and quotes | UUID PK, FKs to `quotation_requests`, `quotations`, `users` |


## Phase 6 — Order Management System Tables (Migration `0005_phase6_orders`)

Revises `0004_phase5_pricing`. All new tables are PostgreSQL-compatible (`Uuid(as_uuid=True)`, `Numeric(12, 2)`, timezone-aware UTC timestamps) and fully reversible via `downgrade()`.

| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `orders` | Core order entity created atomically from accepted quotation | UNIQUE `order_number`, `quotation_request_id`, `accepted_quotation_id`, `conversation_reference_id`; CHECK `progress_percentage` 0–100, `agreed_amount >= 0`; composite indexes `(client_user_id, status)`, `(vendor_profile_id, status)`, `(status, agreed_deadline_at)` |
| `order_status_history` | Immutable audit log of order status transitions | FK `order_id` (RESTRICT), FK `actor_user_id` (SET NULL), index on `created_at` |
| `order_milestones` | Vendor progress milestones for an order | FK `order_id` (CASCADE) |
| `order_deadline_changes` | Controlled deadline extension requests preserving `previous_deadline_at` | FK `order_id` (RESTRICT), status `PENDING`/`APPROVED`/`REJECTED` |
| `order_cancellation_requests` | Client/vendor cancellation requests reviewed by admin | FK `order_id` (RESTRICT), status `PENDING`/`APPROVED`/`REJECTED` |
| `order_disputes` | Dispute records with admin-only `admin_notes` column | FK `order_id` (RESTRICT), index on `status` |
| `order_logistics` | Physical material pickup/delivery coordination | UNIQUE `order_id` (1:1), index on `status`, proof ref string fields (no uploads) |
| `order_logistics_history` | Immutable history of logistics status updates | FK `logistics_id` (RESTRICT), FK `order_id` (RESTRICT) |
| `order_internal_notes` | Strictly ADMIN-only internal operational notes | FK `order_id` (CASCADE); never serialized to clients or vendors |


## Phase 7 — Secure Chat & File Management Tables (Migration `0006_phase7_chat_files`)

Revises `0005_phase6_orders`. Fully reversible via `downgrade()`.

| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `order_conversations` | Per-order conversation scoped to channel (`CLIENT_VENDOR_ADMIN_GROUP`, `ADMIN_CLIENT`, `ADMIN_VENDOR`) | UNIQUE `(order_id, channel)`, indexes on `order_id`, `conversation_reference_id`, `last_message_at` |
| `order_messages` | Immutable user-facing messages with controlled admin moderation fields | FK `conversation_id`, `order_id`, `sender_user_id` (RESTRICT); index `(conversation_id, created_at)` |
| `order_conversation_read_states` | Per-user read cursor and `last_read_at` timestamp | UNIQUE `(conversation_id, user_id)` |
| `order_file_records` | Private order attachment metadata, versioning, SHA-256, and malware scan status | UNIQUE `storage_key`; CHECK `size_bytes > 0`, `version_number >= 1`; indexes `(order_id, category)`, `scan_status` |
| `chat_audit_events` | Immutable audit log for admin messages, moderation, lock/unlock, uploads, and downloads | Indexes on `order_id`, `action`, `created_at` |


## Migration `0007_phase7_file_version_uq` (Revises `0006_phase7_chat_files`)
- Adds unique constraint `uq_order_files_order_cat_name_version` on `order_file_records (order_id, category, original_filename, version_number)`.
- Fully reversible via `downgrade()`.


## Phase 8 (Revised) — Manual Payments & Location Tables (Migration `0008_phase8_manual_pay_loc`)

Revises `0007_phase7_file_version_uq`. Fully reversible via `downgrade()`.

- Added to `orders`: `payment_status`, `service_address`, `service_area`, `service_city`, `service_state`, `service_pin_code`, `service_landmark`, `service_latitude`, `service_longitude`.
- Added to `vendor_profiles`: `service_city`, `service_areas`, `service_pin_codes`, `service_latitude`, `service_longitude`, `accepts_in_person`, `accepts_remote`.
- New tables: `manual_payment_settings`, `payments` (UNIQUE `transaction_reference`, `proof_storage_key`, CHECK `amount > 0`), `payment_status_history`, `service_areas`, `location_audit_events`.


## Migration `0009_phase8_area_exception` (Revises `0008_phase8_manual_pay_loc`)
- Adds to `orders`: `service_area_exception_approved` (`Boolean`, default `false`), `service_area_exception_by_user_id` (FK `users.id`), `service_area_exception_at` (`DateTime(tz)`), `service_area_exception_reason` (`Text`).
- Fully reversible via `downgrade()`.


## Migration `0010_phase8_quotation_service_location` (Revises `0009_phase8_area_exception`)
- Added to `quotation_requests`: `service_address`, `service_area_id` (nullable FK → `service_areas.id`, indexed), `service_city`, `service_state`, `service_pin_code`, `service_landmark`, `service_latitude`, `service_longitude`.
- Added to `orders`: `service_area_id` (nullable FK → `service_areas.id`, indexed).
- All columns are nullable for backward compatibility with historical records. Fully reversible via `downgrade()`.


---

## Phase 9 — Accounting, Vendor Payouts & Manual Refunds (`0011_phase9_accounting_payouts`)

Reversible Alembic migration revising `0010_phase8_quotation_service_location`:

- **`ledger_accounts`**: Chart-of-accounts rows (`ASSET`, `LIABILITY`, `REVENUE`, `EXPENSE`), unique `code`, optional `vendor_profile_id` FK (`RESTRICT`).
- **`journal_entries`**: Immutable double-entry journal headers with unique `idempotency_key`, optional links to `order_id`, `payment_id`, `payout_id`, `refund_id`, and `reverses_entry_id`.
- **`ledger_lines`**: Immutable `DEBIT`/`CREDIT` lines referencing `journal_entries` and `ledger_accounts` (`Numeric(12, 2)`, `CHECK (amount > 0)`).
- **`vendor_payout_accounts`**: Private per-vendor UPI/bank payout destination (`UNIQUE vendor_profile_id`).
- **`vendor_payouts`**: Manual admin-recorded payouts (`Numeric(12, 2)`, `CHECK (amount > 0)`, unique `transaction_reference`).
- **`manual_refunds`**: Full/partial manual client refund requests and payouts (`Numeric(12, 2)`, `CHECK (amount > 0)`, unique `transaction_reference`).
- **`financial_audit_events`**: Immutable audit trail for administrative financial actions.


---

## Phase 9 Remediation (`0012_phase9_recovery_refund_dest`)

Reversible Alembic migration revising `0011_phase9_accounting_payouts` (batch-altering `manual_refunds` without modifying `0001`–`0011`):

- Added columns to `manual_refunds`:
  - `destination_type` (`String(32)`, nullable)
  - `destination_upi_id` (`String(120)`, nullable)
  - `destination_account_holder` (`String(160)`, nullable)
  - `destination_bank_name` (`String(120)`, nullable)
  - `destination_account_number` (`String(64)`, nullable)
  - `destination_ifsc_code` (`String(20)`, nullable)
  - `destination_ownership_confirmed` (`Boolean`, default `false`, NOT NULL)
  - `destination_verified` (`Boolean`, default `false`, NOT NULL)
  - `destination_verified_by_user_id` (`Uuid`, FK `users.id` `ON DELETE SET NULL`, nullable)
  - `destination_verified_at` (`DateTime(timezone=True)`, nullable)
  - `destination_verification_note` (`Text`, nullable)
- Reuses existing `ledger_accounts` table for per-vendor asset account `WRITER_RECEIVABLE:{vendor_profile_id}`.


---

## Phase 10 — Notifications (`0013_phase10_notifications`)

Reversible Alembic migration revising `0012_phase9_recovery_refund_dest`:

- **`notifications`**:
  - `id` (`Uuid`, PK)
  - `user_id` (`Uuid`, FK `users.id` `ON DELETE CASCADE`, indexed)
  - `type` (`String(48)`, indexed)
  - `title` (`String(160)`, NOT NULL)
  - `body` (`Text`, NOT NULL)
  - `link_url` (`String(255)`, nullable)
  - `dedupe_key` (`String(160)`, UNIQUE, indexed, nullable)
  - `is_read` (`Boolean`, default `false`, indexed)
  - `read_at` (`DateTime(timezone=True)`, nullable)
  - `created_at` (`DateTime(timezone=True)`, indexed)
  - Composite index: `ix_notifications_user_read_created (user_id, is_read, created_at)`


---

## Phase 12 — Admin Control Center (`0014_phase12_admin_ops`)

Reversible Alembic migration revising `0013_phase10_notifications`:

- **`admin_audit_events`**: Append-only administrative action log (`actor_user_id`, `action`, `entity_type`, `entity_id`, `outcome`, `reason`, `metadata_json`, `created_at`).
- **`moderation_reports`**: Reported content & complaints queue (`reporter_user_id`, `entity_type`, `entity_id`, `reason`, `description`, `status`, `action_taken`, `admin_notes`, `reviewed_by_user_id`, `reviewed_at`).
- **`platform_announcements`**: Targeted operational notices (`title`, `body`, `target_audience`, `is_active`, `created_by_user_id`).
- **`platform_settings`**: Allowlisted non-secret operational configuration (`key` PK, `value_json`, `description`, `updated_by_user_id`, `updated_at`).


---

## Phase 13 — Writing Language (`0015_phase13_writing_language`)

Reversible Alembic migration revising `0014_phase12_admin_ops` (using `op.batch_alter_table`):

- **`quotation_requests.writing_language`**: `String(24)`, nullable, indexed.
- **`orders.writing_language`**: `String(24)`, nullable, indexed.
- Historical pre-Phase-13 records are intentionally left `NULL` (reported as `UNSPECIFIED` in analytics) rather than arbitrarily backfilled.
- Reuses existing **`vendor_languages`** table for writer supported languages (`Hindi` / `English`).


---

## Phase 14 — Verified Reviews & Ratings (`0016_phase14_reviews_and_ratings`)

Reversible Alembic migration revising `0015_phase13_writing_language`:

- **`order_reviews`**:
  - `id` (UUID PK), `order_id` (`UNIQUE` FK → `orders.id`, `RESTRICT`), `client_user_id` (FK → `users.id`, `RESTRICT`), `vendor_profile_id` (FK → `vendor_profiles.id`, `RESTRICT`).
  - `rating` (`SmallInteger`, `CHECK rating >= 1 AND rating <= 5`).
  - `comment` (`Text`, nullable), `vendor_reply` (`Text`, nullable), `vendor_replied_at` (`DateTime(tz)`).
  - Moderation fields: `is_hidden` (`Boolean`, default `false`), `moderation_reason` (`Text`, nullable), `moderated_by_user_id` (FK → `users.id`, `SET NULL`), `moderated_at` (`DateTime(tz)`).
  - Indexes: `ix_order_reviews_order_id` (unique), `ix_order_reviews_client_user_id`, `ix_order_reviews_vendor_profile_id`, `ix_order_reviews_created_at`, `ix_order_reviews_vendor_hidden_created` (`(vendor_profile_id, is_hidden, created_at)`).


---

## Phase 15 — Task 1: Database Production Validation

- **Alembic chain verified (offline PostgreSQL DDL):** Single linear head `0016_phase14_reviews_and_ratings` (`0001`→`0016`). `alembic upgrade head --sql` compiled `1,523` lines of transactional PostgreSQL DDL (`68` `CREATE TABLE` / `CREATE UNIQUE INDEX` / `ALTER TABLE ... ADD CONSTRAINT` ops) with zero SQLite-only artifacts. `alembic downgrade 0016_phase14_reviews_and_ratings:base --sql` compiled `336` lines cleanly.
- **Connection pooling hardening (`backend/app/core/config.py`, `backend/app/db/session.py`):** Added `DB_POOL_TIMEOUT_SECONDS` (default `30`, `5..120`) and `DB_POOL_RECYCLE_SECONDS` (default `1800`, `60..7200`), guarded QueuePool arguments for non-SQLite URLs, and added explicit `session.rollback()` on unhandled request exceptions in `get_db()`.
- **Expanded live PostgreSQL integration suite (`backend/tests/test_phase11_postgres_integration.py`):** Covers full `upgrade -> downgrade -> upgrade`, `SELECT ... FOR UPDATE` planner path, two-session `NOWAIT` lock contention, `JournalEntry` / `LedgerLine` `UNIQUE` & `CHECK (amount > 0)` + rollback safety, `OrderReview` FK & `CHECK (rating 1..5)`, and unreachable connection `OperationalError`. All 6 remain honestly skipped locally because `TEST_POSTGRES_URL` is not configured.
- **Performance findings (no schema changes required):** Bulk `GROUP BY` queries already prevent N+1 on writer active-order counts (`capacity.py`) and writer ratings (`reviews.py`). All financial queries use parameterized SQLAlchemy expressions. No raw string-interpolated SQL exists in `backend/app/`.
- **Manual staging steps required:** Set `TEST_POSTGRES_URL=postgresql+psycopg://...` (isolated staging/test DB) and run `pytest tests/test_phase11_postgres_integration.py -v`, verify TLS (`sslmode=require`) on RDS, configure least-privilege app DB user, and run an RDS PITR backup/restore drill.
