# Assignment Wale — Vercel + Supabase (₹0) Migration Blueprint

> **Audit Verdict:** **VIABLE FOR NON-COMMERCIAL STAGING / DEMO ONLY — NOT COMPLIANT OR SAFE FOR ₹0 COMMERCIAL PRODUCTION.**
> This blueprint audits the existing Phase 1–15 codebase without modifying code, running migrations, or provisioning cloud resources.

---

## 1. Critical Blockers & Policy Findings (Read First)

| Blocker | Severity | Detail |
| --- | --- | --- |
| **Vercel Hobby bans commercial use** | **CRITICAL (Legal/ToS)** | Vercel's Terms of Service restrict Hobby (`₹0`) strictly to **personal, non-commercial use**. Assignment Wale is a revenue-generating marketplace (platform commission, client payments, writer payouts). Commercial production requires **Vercel Pro (`$20/mo/seat`)** or a commercial-allowed alternative. |
| **ClamAV cannot run on Vercel or Supabase** | **CRITICAL (Security)** | `ClamAVSocketScanner` connects over TCP `3310` to a persistent `clamd` daemon. Neither Vercel Functions nor Supabase hosts `clamd`. Under the mandatory **fail-closed** policy (`MALWARE_SCAN_ENABLED=true`), **all 5 upload endpoints return HTTP `503`** unless an external scanner is hosted. |
| **Zero backups / PITR on Supabase Free** | **CRITICAL (Financial)** | Supabase Free includes **no automated daily backups and no PITR**. Unacceptable for an immutable double-entry financial ledger (`journal_entries`, `ledger_lines`, `payments`, `vendor_payouts`, `manual_refunds`). |
| **7-day inactivity auto-pause** | **HIGH (Availability)** | Supabase Free pauses projects after 7 days of low/no DB activity until manually restored in the dashboard. |
| **In-memory `MetricsCollector` & `RateLimiter`** | **MEDIUM (Architecture)** | Serverless functions are stateless/ephemeral. Process-local `SlidingWindowRateLimiter` and `MetricsCollector` do not share state across Vercel invocations. |

---

## 2. Existing vs. Proposed ₹0 Architecture (Staging/Demo)

- **Existing (Phase 1–15 target):** Next.js 15 on AWS Amplify + FastAPI container on ECS Fargate + RDS PostgreSQL 16 + ElastiCache Redis 7.1 + private S3/KMS + private ClamAV ECS task.
- **Proposed ₹0 Staging Architecture:**
  - **Frontend:** Next.js 15 App Router deployed on **Vercel Hobby** (`rootDirectory: frontend`, non-commercial staging only).
  - **Backend API:** FastAPI mounted as a **Vercel Python Serverless Function** (e.g., `api/index.py` wrapping `app.main:app`) — *note: single-function FastAPI catch-all avoids per-route cold starts*.
  - **Database:** **Supabase Free PostgreSQL** via **Supavisor** shared pooler (`IPv4`, port `6543` transaction mode for runtime; direct/session mode for Alembic DDL).
  - **Storage:** **Supabase Storage** (private bucket, `1 GB` limit) behind a new `SupabaseStorageBackend` adapter implementing the existing `StorageBackend` Protocol in `backend/app/services/storage.py`.
  - **Rate Limiting:** **PostgreSQL-backed** `PostgresSlidingWindowRateLimiter` (new backend behind existing `RateLimiterBackend` Protocol) replacing Redis on ₹0 tier.
  - **Malware Scanning:** **No free native replacement** on Vercel/Supabase — requires a separate free container host (e.g., Oracle Cloud Always Free VM running `clamd`) or explicit non-production staging bypass (`MALWARE_SCAN_ENABLED=false`, never in production).

---

## 3. Official Free-Tier Quotas & Restrictions

### Vercel Hobby (`₹0`)
- **Commercial use:** **Prohibited** (personal/non-commercial only; risk of suspension).
- **Invocations:** `1,000,000` / month.
- **Active CPU:** `4` CPU-hours / month.
- **Provisioned Memory:** `360` GB-hours / month; max **`2 GB`** per function.
- **Max Execution Duration:** `300s` (default/max on Hobby).
- **Python Bundle Size:** up to `500 MB` uncompressed.
- **Overages:** No billing; project/team paused for remainder of 30-day cycle if exceeded.
- **Request Body Size Limit (important!):** Vercel Serverless Functions enforce a **4.5 MB request body limit** — **conflicts with existing upload caps** (`5 MB` profile photos, `15 MB` documents, `20 MB` order attachments, `10 MB` payment proofs)! Uploads > 4.5 MB **must** use direct-to-Supabase signed upload URLs.

### Supabase Free (`₹0`)
- **Active projects:** Max `2` per org.
- **Database size:** `500 MB` per project (Nano shared compute, ~`0.5 GB` RAM).
- **File storage:** `1 GB` total (`50 MB` max file upload).
- **Egress (bandwidth):** `10 GB` / month (`5 GB` uncached + `5 GB` cached).
- **Auth MAUs:** `50,000` MAUs included.
- **Edge Functions:** `500,000` invocations / month.
- **Realtime:** `200` peak concurrent connections, `2M` messages / month.
- **Backups / PITR:** **None included.**
- **Log retention:** `1` day.
- **Inactivity pause:** Automatic after **7 days** of low/no activity.
- **Connection pooler:** Shared **Supavisor** (`IPv4`-only).

---

## 4. Backend Dependency & Endpoint Compatibility Matrix

### Python Dependencies (`backend/requirements.txt`)
- Compatible with Vercel Python runtime (`<= 500 MB`): `fastapi`, `pydantic`, `pydantic-settings`, `email-validator`, `sqlalchemy`, `alembic`, `psycopg[binary]`, `argon2-cffi`, `PyJWT`, `google-auth`, `requests`, `httpx`, `python-multipart`.
- Unused / optional on Vercel + Supabase: `uvicorn[standard]` (Vercel provides ASGI runner), `boto3` (not needed if using Supabase Storage), `redis` (not needed if using PostgreSQL rate limiting).

### Endpoint Compatibility Matrix

| Router / Feature | Direct Vercel + Supabase? | Required Adaptation |
| --- | --- | --- |
| `health.py` (`/health`, `/health/live`, `/health/ready`) | **YES** | Readiness reports `redis: not_configured` when using PG rate limiter. |
| `auth.py`, `portals.py` | **YES** | Keep existing Argon2id + HttpOnly JWT + CSRF; cross-origin cookie domains require `SameSite=None; Secure` OR Vercel rewrites (`/api/v1/*` proxied to same domain — **preferred**!). |
| `client_profile.py`, `vendor_profile.py`, `writers.py` | **YES** (uploads > 4.5 MB need signed URL) | Replace `LocalStorageBackend` with `SupabaseStorageBackend`. |
| `pricing.py`, `quotations.py`, `admin_pricing.py` | **YES** | Preserves `SELECT ... FOR UPDATE` inside short DB transactions. |
| `orders.py`, `admin_orders.py`, `locations.py` | **YES** | No changes needed. |
| `manual_payments.py` | **PARTIAL** | Proof uploads > 4.5 MB hit Vercel 4.5 MB payload cap → requires signed upload URL flow. |
| `accounting.py` | **YES** | Preserves `Decimal`, `idempotency_key`, and immutable double-entry ledger. |
| `chat.py`, `media.py` | **PARTIAL** | Attachments > 4.5 MB hit Vercel cap; ClamAV TCP `3310` cannot run on Vercel. |
| `notifications.py`, `admin_ops.py`, `reviews.py`, `analytics.py` | **YES** | `analytics` CSV/XLSX/PDF exports are pure stdlib and fit easily within limits. |
| `GET /api/v1/admin/metrics` | **PARTIAL** | Ephemeral per-invocation memory — cannot aggregate across cold starts without DB/external metrics. |

---

## 5. Technical Strategies

### A. Database & Serverless Connection Pooling *(Compatibility Implemented)*
- **Models & Migrations:** All 16 Alembic migrations (`0001`→`0016_phase14_reviews_and_ratings`) already compile cleanly to PostgreSQL 16 DDL (`1,523` lines, zero SQLite-only artifacts).
- **Implemented in `config.py`, `session.py`, and `alembic/env.py`:**
  - `normalize_database_url()` automatically converts `postgres://` and `postgresql://` → `postgresql+psycopg://` while preserving all query parameters (`sslmode=require`, etc.) and never logging credentials.
  - `DB_POOL_MODE=null` selects `sqlalchemy.pool.NullPool` and omits all QueuePool-only args (`pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle`); `DB_POOL_MODE=queue` (default) preserves existing behavior.
  - `DB_DISABLE_PREPARED_STATEMENTS=true` passes `connect_args={"prepare_threshold": None}` to `psycopg` v3 for Supavisor transaction pooling (port `6543`).
  - `ALEMBIC_DATABASE_URL` allows running `alembic upgrade head` against the **Direct or Session Pooler URL** (port `5432`) without touching runtime port `6543` (`env.py` prefers `ALEMBIC_DATABASE_URL` when set and keeps `NullPool`).
- **Financial Ledger Integrity:** All `SELECT ... FOR UPDATE`, `UNIQUE(idempotency_key)`, `CHECK (amount > 0)`, and double-entry balancing work identically inside single-request PostgreSQL transactions on Supavisor transaction mode.

### B. Authentication Strategy (Recommendation: Keep Existing Auth!)
- **Do NOT migrate to Supabase Auth right now.** The existing Phase 2 system already provides Argon2id hashing, HttpOnly rotating refresh tokens with replay detection, Google OAuth, email verification, password reset, CSRF double-submit, `CLIENT`/`VENDOR`/`ADMIN` RBAC, and `AuthAuditEvent`.
- **Migrating to Supabase Auth** would require rewriting `users`, `auth_sessions`, `refresh_tokens`, `RoleGuard`, CSRF, and all 91 backend tests with zero security gain (and introduces vendor lock-in).
- **Cookie Fix for Vercel:** Proxy `/api/v1/*` via `next.config.ts` rewrites (same-origin) so `HttpOnly; SameSite=Lax; Secure` cookies work seamlessly without cross-site `SameSite=None` pitfalls.

### C. Storage & Fail-Closed Malware Scanning Strategy
- Add a `SupabaseStorageBackend` adapter implementing the existing `StorageBackend` Protocol (private bucket, service-role key backend-only, signed download URLs with `30..3600s` TTL).
- To bypass Vercel's `4.5 MB` request body cap for large uploads (5–20 MB), add a signed-upload-URL flow: validate metadata → upload to private quarantine prefix → scan → move to active prefix (never serve unscanned objects).
- **Malware Scanning:** Under ₹0 budget, ClamAV requires a separate always-free VM (e.g., Oracle Cloud Always Free ARM) running `clamd`, exposed only via authenticated tunnel/firewall. **Do NOT disable `MALWARE_SCAN_ENABLED` in production.**

### D. PostgreSQL-Backed Distributed Rate Limiting
- Implement `PostgresSlidingWindowRateLimiter` behind the existing `RateLimiterBackend` Protocol:
  - Table `rate_limit_hits(key VARCHAR(160), window_start TIMESTAMPTZ, count INT, PRIMARY KEY(key, window_start))` (fixed-window or dual-window atomic `INSERT ... ON CONFLICT DO UPDATE SET count = count + 1 RETURNING count`).
  - Zero Redis cost, strongly consistent across all Vercel serverless invocations, bounded periodic cleanup of expired rows (`window_start < now() - interval '1 hour'`).
  - Preserves fail-closed HTTP `503` if PostgreSQL is unreachable.
  - Trade-off: adds ~1–2 ms write load per rate-limited request on the 500 MB Nano DB.

### E. Frontend API & Environment Variables Audit
- Single centralized URL: `NEXT_PUBLIC_API_BASE_URL` in `frontend/src/lib/env.ts` (all API modules use `apiRequest()`).
- If using same-origin Vercel rewrites, set `NEXT_PUBLIC_API_BASE_URL=/api/v1`.
- **No frontend code rewrite required.**

---

## 6. Security Risks & Mitigations

- **Commercial ToS suspension (Vercel Hobby):** Only use Hobby for non-commercial testing/staging; upgrade to Pro or migrate host before taking real client payments.
- **No backups on Supabase Free:** Run a scheduled external `pg_dump` (e.g., GitHub Actions cron → encrypted private artifact/storage) even for staging if preserving test data matters.
- **Service-role key exposure:** Keep Supabase `service_role` key strictly in backend server env vars — **never** in `NEXT_PUBLIC_*`.
- **Cross-origin CSRF/cookies:** Use same-origin rewrites rather than relaxing CORS or `SameSite`.

---

## 7. Migration Sequence & Rollback Strategy

1. **Pre-req:** Provision isolated Supabase Free project (note region `ap-south-1` Mumbai).
2. Run `alembic upgrade head` against direct/session DB URL (`5432`) and confirm `0016_phase14_reviews_and_ratings`.
3. Add `NullPool` + `prepare_threshold=None` serverless DB option (feature-flagged via `DB_POOL_MODE=null`).
4. Add `PostgresSlidingWindowRateLimiter` (`RATE_LIMIT_BACKEND=postgres`) + migration `0017`.
5. Add `SupabaseStorageBackend` (`STORAGE_BACKEND=supabase`) + private bucket.
6. Add `api/index.py` entrypoint + `vercel.json` + same-origin rewrite in `frontend/next.config.ts`.
7. Decide ClamAV hosting (external free VM vs. staging-only notice).
8. Run all 13 live integration checks + Playwright E2E against staging.
- **Rollback:** All new adapters sit behind existing Protocol/env-flag switches (`STORAGE_BACKEND=local|s3|supabase`, `RATE_LIMIT_BACKEND=memory|redis|postgres`, `DB_POOL_MODE=queue|null`). Existing AWS Terraform and ECS Dockerfile remain completely untouched and reversible.

---

## 8. Remaining Blockers

- **Vercel Hobby commercial-use ban** (must upgrade or switch host for commercial production).
- **Zero backups / 7-day auto-pause** on Supabase Free.
- **No native ClamAV hosting** on Vercel or Supabase.
- **Vercel `4.5 MB` serverless payload limit** conflicts with `5–20 MB` upload caps.
- **Live PostgreSQL validation** still pending (no `TEST_POSTGRES_URL` locally).
