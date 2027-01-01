# Project Review Log (Cumulative)

This document tracks completed phases, architecture decisions, dependencies, verified test outputs, security controls, known limitations, and remaining manual steps. Update this file at the end of every phase — do not delete prior phase records.

---

## Phase 1 — Project Foundation & Design System

**Status:** Complete (awaiting explicit approval for Phase 2)
**Date:** 2026-12-30
**Note on Phase 0:** No Phase 0 planning documents were present in the repository at the start of Phase 1 (only an initial `README.md` containing `# assignment_wale` existed). Phase 1 was scaffolded directly from the approved specification.

### 1. Implementation Summary

Built the complete monorepo foundation for the **Youth-Focused Academic Services Marketplace** (`Acadly` placeholder brand) without implementing marketplace business modules (auth logic, listings, orders, payments, messaging, or business DB schema).

### 2. Architecture & Folder Structure

```text
.
├── frontend/                  # Next.js 15 (App Router), React 19, TypeScript (strict), Tailwind, shadcn/ui
│   ├── src/app/               # Routes: /, /login, /register, /client, /vendor, /admin
│   ├── src/components/
│   │   ├── layouts/           # PublicLayout, AuthLayout, DashboardLayout
│   │   ├── providers/         # ThemeProvider (next-themes)
│   │   ├── shared/            # BrandLogo, ThemeToggle, SystemStatusCard, DesignSystemShowcase, DashboardPlaceholder
│   │   └── ui/                # 13 reusable primitives (avatar, badge, button, card, dialog, dropdown-menu, empty-state, input, label, skeleton, sonner, table, tabs)
│   ├── src/config/            # Site config & brand placeholder
│   └── src/lib/               # env.ts, utils.ts (cn), api/client.ts, api/health.ts, api/client.test.ts
├── backend/                   # Python, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic
│   ├── alembic/               # Migration scaffold (no business tables yet)
│   ├── app/
│   │   ├── api/v1/            # Versioned router & GET /api/v1/health
│   │   ├── core/              # config.py, logging.py, security.py, exceptions.py
│   │   ├── db/                # base.py (empty metadata), session.py (lazy PostgreSQL engine)
│   │   └── schemas/           # common.py (ErrorResponse), health.py (HealthResponse)
│   ├── tests/                 # conftest.py, test_config.py, test_health.py, test_security_and_errors.py
│   └── Dockerfile             # Multi-stage non-root container for AWS ECS Fargate
├── infrastructure/            # AWS Amplify (amplify.yml), ECS Fargate template, S3/KMS/Secrets Manager/CloudWatch notes
├── docs/                      # DEVELOPMENT_GUIDE.md, ENVIRONMENT_VARIABLES.md, SECURITY.md
├── scripts/                   # dev-backend.ps1, dev-frontend.ps1, verify-all.ps1
├── .github/                   # workflows/ci.yml, PULL_REQUEST_TEMPLATE.md, ISSUE_TEMPLATE/bug_report.md
├── .env.example
├── .editorconfig
├── .gitignore
├── PROJECT_REVIEW.md
└── README.md
```

### 3. Features Implemented

- **Frontend Foundation:** Next.js 15 App Router, React 19, strict TypeScript (`strict`, `noUncheckedIndexedAccess`, `noImplicitOverride`), Tailwind CSS v3, shadcn/ui conventions, ESLint 9, Prettier, Vitest.
- **Design System:** Deep Navy (`#0B1020`), Electric Purple (`#7C3AED`), Lime Accent (`#A3E635`), light/dark themes with `next-themes`, typography (`Inter` & `JetBrains Mono`), spacing/radii tokens, and 13 reusable UI components.
- **Application Layouts:** `PublicLayout`, `AuthLayout`, and shared responsive `DashboardLayout` with notification and user menu placeholders.
- **Initial Routes (Placeholders Only):** `/`, `/login`, `/register`, `/client`, `/vendor`, `/admin`.
- **Backend Foundation:** FastAPI app factory, Pydantic v2 `Settings`, API versioning (`/api/v1`), structured JSON logging with `request_id` correlation, global safe exception handlers, strict CORS allowlist, security headers middleware, OpenAPI disabled in production, `GET /api/v1/health`.
- **Database Prep:** SQLAlchemy 2.x declarative `Base` (0 tables) and lazy PostgreSQL engine/session factory; Alembic initialized cleanly.
- **Frontend-Backend Integration:** Centralized `apiRequest()` client with timeout, network/unavailable error normalization, and `SystemStatusCard` live health widget.
- **AWS Prep & Tooling:** Amplify build spec, ECS Fargate task template, CloudWatch-ready JSON logs, non-root Dockerfile, PowerShell dev/verify scripts, GitHub Actions CI workflow, PR/issue templates.

### 4. Key Files Created / Modified

- **Root:** `.gitignore`, `.editorconfig`, `.env.example`, `README.md` (updated), `PROJECT_REVIEW.md`
- **Docs:** `docs/DEVELOPMENT_GUIDE.md`, `docs/ENVIRONMENT_VARIABLES.md`, `docs/SECURITY.md`
- **Infrastructure & CI:** `infrastructure/README.md`, `infrastructure/amplify.yml`, `infrastructure/ecs-task-definition.example.json`, `.github/workflows/ci.yml`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/bug_report.md`
- **Scripts:** `scripts/dev-backend.ps1`, `scripts/dev-frontend.ps1`, `scripts/verify-all.ps1`
- **Backend:** `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `.env.example`, `Dockerfile`, `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`, `app/main.py`, `app/core/{config,logging,security,exceptions}.py`, `app/db/{base,session}.py`, `app/schemas/{common,health}.py`, `app/api/v1/router.py`, `app/api/v1/endpoints/health.py`, `tests/{conftest,test_config,test_health,test_security_and_errors}.py`
- **Frontend:** `package.json`, `package-lock.json`, `tsconfig.json`, `next.config.ts`, `postcss.config.mjs`, `tailwind.config.ts`, `components.json`, `eslint.config.mjs`, `.prettierrc.json`, `vitest.config.ts`, `.env.example`, `src/app/{globals.css,layout.tsx,page.tsx}`, `src/app/{login,register,client,vendor,admin}/page.tsx`, `src/components/{ui,layouts,providers,shared}/*`, `src/config/site.ts`, `src/lib/{env,utils}.ts`, `src/lib/api/{client,health,client.test}.ts`

### 5. Dependencies & Configurations

- **Frontend runtime:** `next` (`^15.3.0`, resolved `15.5.31`), `react`/`react-dom` (`^19.0.0`), `next-themes`, `lucide-react`, `sonner`, `class-variance-authority`, `clsx`, `tailwind-merge`, `tailwindcss-animate`, Radix UI primitives (`avatar`, `dialog`, `dropdown-menu`, `label`, `slot`, `tabs`).
- **Frontend dev:** `typescript`, `tailwindcss` (`^3.4.17`), `postcss`, `autoprefixer`, `eslint`, `eslint-config-next`, `prettier`, `vitest` (`3.2.7`).
- **Backend runtime:** `fastapi` (`0.170.3`), `uvicorn[standard]` (`0.58.0`), `pydantic` (`2.14.4`), `pydantic-settings` (`2.16.4`), `sqlalchemy` (`2.1.10`), `alembic` (`1.20.1`), `psycopg[binary]` (`3.3.11`).
- **Backend dev:** `pytest` (`8.4.2`), `httpx` (`0.29.0`), `ruff` (`0.17.8`).
- **Total npm packages installed:** `448`.

### 6. Audit & Post-Fix Validation Results (Exact Verified Outputs)

#### Fix Applied During Audit Remediation
- **`backend/app/core/security.py`:** Moved `response` security header assignment and `logger.info("http_request", ...)` inside the `try:` block before `request_id_ctx.reset(token)` in `finally:`. Previously, the structured access log emitted `"request_id": "-"` because the context variable was reset before logging.

#### Backend Verification (`backend/`)
- `python -m compileall -q app`: **PASS** (exit `0`)
- `ruff check app tests`: **PASS** (`All checks passed!`)
- `pytest`: **PASS** (`10 passed, 1 warning in 0.19s`)
  - Warning: `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`
- Live FastAPI smoke test with `X-Request-ID: audit-req-12345` and `Origin: http://localhost:3000`: **PASS**
  - Response: `STATUS: 200`, `X-Request-ID Header: audit-req-12345`, `CORS: http://localhost:3000`
  - Payload: `{"status":"ok","service":"Acadly API","version":"0.1.0","environment":"development","timestamp":"2026-12-29T21:14:45.658474Z","database_configured":false,"database_status":"not_configured"}`
  - Log line: `{"timestamp": "2026-12-29T21:14:45.659377+00:00", "level": "INFO", "logger": "app.http", "message": "http_request", "request_id": "audit-req-12345", "method": "GET", "path": "/api/v1/health", "status_code": 200, "duration_ms": 4.81, "event": "http_request"}`

#### Frontend Verification (`frontend/`)
- `npm run typecheck` (`tsc --noEmit`): **PASS** (exit `0`)
- `npm run lint` (`next lint`): **PASS** (`No ESLint warnings or errors`; deprecation notice for Next.js 16)
- `npm run test` (`vitest run`): **PASS** (`1 passed (1)`, `3 passed (3)` in `2.08s`)
- `npm run build` (`next build`): **PASS** (`Next.js 15.5.31`, `Compiled successfully in 2.8s`, `9/9` static pages generated: `/`, `/_not-found`, `/admin`, `/client`, `/login`, `/register`, `/vendor`)
- Live Next.js `next start` smoke test (from Phase 1 audit prior to docs/backend-only fix): all 6 routes returned HTTP `200` with `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`.

### 7. Security Measures Implemented

- Environment-only configuration; no hardcoded secrets, keys, or database credentials (secret scan returned `0` matches).
- `.gitignore` excludes `.env*`, private keys, virtualenvs, `node_modules`, build artifacts, and local DB files.
- Strict CORS allowlist (`*` rejected when `APP_ENV=production`).
- Security headers on both backend (`X-Request-ID`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, HSTS in production) and frontend (`next.config.ts`, `poweredByHeader: false`).
- Standardized safe error envelope (`ErrorResponse`) catching `StarletteHTTPException`, `RequestValidationError`, and unhandled `Exception` without leaking stack traces or internals.
- `GET /api/v1/health` exposes only non-sensitive metadata and boolean/status DB configuration indicator (never `DATABASE_URL`).
- OpenAPI docs (`/docs`, `/redoc`, `/openapi.json`) disabled when `APP_ENV=production`.
- No fake authentication implemented (`/login` and `/register` are clearly labeled UI-only placeholders).
- Non-root multi-stage `backend/Dockerfile` (`appuser`, UID `10001`).

### 8. Known Limitations

- **PostgreSQL live connection not yet verified:** No local PostgreSQL server (`psql`) or Docker runtime is installed on the dev machine; SQLAlchemy and Alembic are configured and import cleanly, but live DB connectivity and migrations have not been tested.
- **GitHub Actions not yet remotely verified:** `.github/workflows/ci.yml` passes local `pyyaml` validation and mirrors local commands, but has not yet executed on GitHub.
- **Browser interaction tests still pending:** Dark/light theme click toggling, modal/dropdown focus behavior, and live frontend-to-backend browser rendering have not been tested with Playwright or React Testing Library yet.
- **Tooling deprecation notices:** `next lint` warns of deprecation in Next.js 16; `eslint@9.39.5` printed a deprecation warning on install; Starlette `TestClient` emits a deprecation warning regarding `httpx` vs `httpx2`.
- **Missing Phase 0 planning docs:** None were present in the repository when Phase 1 started.

### 9. Remaining Manual Configuration

1. Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env.local`.
2. Provision or start a PostgreSQL instance and set `DATABASE_URL` in `backend/.env` before starting Phase 2 schema/migrations.
3. Replace `<AWS_ACCOUNT_ID>`, `<AWS_REGION>`, `<SECRET_NAME>`, and `<AMPLIFY_APP_DOMAIN>` placeholders in `infrastructure/ecs-task-definition.example.json` during cloud setup.
4. Push repository to GitHub to trigger and verify `.github/workflows/ci.yml`.
5. Decide whether to keep `Acadly` or update the brand placeholder in `frontend/src/config/site.ts` and `backend/app/core/config.py`.


---

## Phase 2 — Authentication & Authorization

**Status:** Complete (awaiting explicit approval for Phase 3)
**Date:** 2026-12-30

### 1. Phase 2 Implementation Summary

Implemented real, hardened authentication, session lifecycle, Google OAuth 2.0 integration, email verification, password reset, CSRF protection, rate limiting, brute-force lockout, audit logging, and strict backend-authoritative RBAC (`CLIENT`, `VENDOR`, `ADMIN`) across FastAPI and Next.js. No Phase 3 marketplace business modules were implemented.

### 2. Architecture Decisions

- **Cookie-based sessions + JWT + hashed opaque refresh tokens:** No tokens stored in `localStorage` or `sessionStorage`. Short-lived JWT access tokens (`acadly_access_token`, `HttpOnly`) pair with rotating opaque refresh tokens (`acadly_refresh_token`, `HttpOnly`, `Path=/api/v1/auth`) stored only as SHA-256 digests in the database.
- **Double-submit CSRF protection:** State-changing cookie-authenticated endpoints enforce `X-CSRF-Token` matching `acadly_csrf_token` via constant-time comparison.
- **Single PostgreSQL database with portable SQLAlchemy 2.0 `Uuid` types:** Models and Alembic migration `0001_phase2_auth_and_rbac.py` use PostgreSQL UUIDs natively while running deterministically on isolated in-memory SQLite during pytest.
- **Backend RBAC as single source of truth:** Every protected route queries active session + authoritative DB roles (`require_roles(...)`). Frontend `RoleGuard` is supplementary.
- **Extensible admin subroles:** `user_roles.admin_subrole` column is included for future staff tiers without building admin staff management in Phase 2.

### 3. Authentication & OAuth Flows

- **Email/Password Registration:** Validates strong passwords (10–128 chars, upper/lower/digit) and normalized unique email; restricts public role strictly to `CLIENT` or `VENDOR`; hashes password with Argon2id; issues single-use email verification token; creates session and cookies.
- **Email/Password Login:** Enforces sliding-window rate limits (by IP and hashed email) and account lockout after failed attempts; returns safe generic errors.
- **Refresh Token Rotation & Reuse Detection:** Rotating refresh tokens revoke the prior token and link `replaced_by_token_id`. Replaying a revoked token immediately revokes the entire session and token family, logs `refresh_token_reuse_detected`, clears cookies, and returns `401`.
- **Google OAuth 2.0:** `/auth/oauth/google/start` creates signed `state` + `nonce` cookie and returns Google authorization URL (`503` if unconfigured — never faked). `/auth/oauth/google/callback` verifies `state`, exchanges code via `httpx`, and validates ID token signature, issuer, audience, expiration, and `nonce` via `google-auth`. New Google users must complete `/auth/oauth/onboarding` choosing strictly `CLIENT` or `VENDOR`.
- **Email Verification & Password Reset:** Single-use expiring tokens stored as SHA-256 hashes; resend & forgot-password endpoints are rate-limited and enumeration-safe. Completing password reset revokes all active sessions.

### 4. Role & Permission Design

- Primary roles: `CLIENT`, `VENDOR`, `ADMIN`.
- Public registration and OAuth onboarding strictly reject `ADMIN` (`422`).
- Protected API routes: `GET /api/v1/client/me`, `GET /api/v1/vendor/me`, `GET /api/v1/admin/me`, and `PATCH /api/v1/admin/users/{user_id}/role` (`ADMIN` + CSRF; prevents self-demotion from `ADMIN`).
- Frontend route protection: `RoleGuard` wraps `/client`, `/vendor`, and `/admin` — redirects unauthenticated users to `/login?next=<path>`, routes incomplete OAuth users to `/auth/callback?onboarding=1`, and shows `403 Access Denied` on cross-role access.

### 5. Database Models & Alembic Migration

- Migration: `backend/alembic/versions/0001_phase2_auth_and_rbac.py`
- Tables (8): `users`, `user_roles`, `auth_sessions`, `refresh_tokens`, `email_verification_tokens`, `password_reset_tokens`, `oauth_accounts`, `auth_audit_events`.
- All tables use UUID primary keys, UTC timestamps, proper foreign keys, unique constraints, and indexes.

### 6. Security Measures Implemented

- Argon2id password hashing (`argon2-cffi`).
- SHA-256 hashed storage for refresh, email verification, and password reset tokens.
- Short-lived JWT access tokens (`PyJWT`) with `iss`, `aud`, `iat`, `exp`, `jti`, `sid`, `type="access"`.
- Refresh token rotation + family revocation on reuse detection.
- Sliding-window rate limiting on register, login, forgot/reset password, and resend verification.
- Account lockout on repeated failed logins.
- HttpOnly, SameSite=Lax, environment-aware Secure cookies + double-submit CSRF protection.
- CORS allowlist updated to include `X-CSRF-Token`.
- Account enumeration protection on forgot-password and resend-verification.
- Immutable sanitized `auth_audit_events` (no passwords, tokens, or secrets).
- Zero secrets hardcoded; zero tokens stored in `localStorage`.

### 7. Files Created / Updated in Phase 2

- **Backend created:** `app/models/__init__.py`, `app/models/auth.py`, `alembic/versions/0001_phase2_auth_and_rbac.py`, `app/core/rate_limit.py`, `app/core/auth_crypto.py`, `app/schemas/auth.py`, `app/services/__init__.py`, `app/services/email.py`, `app/services/oauth.py`, `app/services/auth.py`, `app/api/deps.py`, `app/api/v1/endpoints/auth.py`, `app/api/v1/endpoints/portals.py`, `tests/test_auth_and_rbac.py`.
- **Backend updated:** `requirements.txt`, `requirements-dev.txt`, `.env.example`, `alembic/env.py`, `app/core/config.py`, `app/api/v1/router.py`, `app/main.py`.
- **Frontend created:** `src/lib/api/auth.ts`, `src/components/providers/auth-provider.tsx`, `src/components/auth/password-input.tsx`, `src/components/auth/google-signin-button.tsx`, `src/components/auth/role-guard.tsx`, `src/app/forgot-password/page.tsx`, `src/app/reset-password/page.tsx`, `src/app/verify-email/page.tsx`, `src/app/auth/callback/page.tsx`.
- **Frontend updated:** `src/lib/api/client.ts`, `src/lib/api/client.test.ts`, `src/app/layout.tsx`, `src/app/login/page.tsx`, `src/app/register/page.tsx`, `src/components/layouts/auth-layout.tsx`, `src/components/layouts/dashboard-layout.tsx`, `src/components/shared/dashboard-placeholder.tsx`.
- **Docs updated/created:** `docs/AUTHENTICATION_ARCHITECTURE.md`, `docs/DATABASE_SCHEMA.md`, `docs/ENVIRONMENT_VARIABLES.md`, `README.md`, `PROJECT_REVIEW.md`.

### 8. Dependencies Added / Updated

- Backend runtime (`backend/requirements.txt`): `email-validator>=2.2.0,<3.0.0`, `argon2-cffi>=23.1.0,<26.0.0`, `PyJWT>=2.9.0,<3.0.0`, `google-auth>=2.35.0,<3.0.0`, `requests>=2.32.0,<3.0.0`, `httpx>=0.27.0,<1.0.0` (moved from dev).
- Frontend: No new npm packages required.

### 9. Commands Executed & Exact Test Results

- **Backend (`backend/`):**
  - `python -m compileall -q app alembic`: **PASS** (exit `0`)
  - `ruff check app tests alembic`: **PASS** (`All checks passed!`)
  - `pytest`: **PASS** (`20 passed, 1 warning in 4.09s`)
    - Covered: register, duplicate email, weak password / bad email / `ADMIN` block, login, wrong password, account lockout, email verification (single-use + expired), password reset (session revocation + expired), refresh token rotation + reuse detection, logout + CSRF + session revocation, expired access JWT rejection, Google OAuth state validation + onboarding + `ADMIN` block, RBAC cross-role isolation + admin role update + self-demotion block, plus Phase 1 config/health/security tests.
- **Frontend (`frontend/`):**
  - `npm run typecheck` (`tsc --noEmit`): **PASS** (exit `0`)
  - `npm run lint` (`next lint`): **PASS** (`✔ No ESLint warnings or errors`)
  - `npm run test` (`vitest run`): **PASS** (`1 passed (1)`, `4 passed (4)` in `1.53s`)
  - `npm run build` (`next build`): **PASS** (`Next.js 15.5.31`, `Compiled successfully in 10.3s`, `13/13` static pages generated)

### 10. Known Limitations & Remaining Manual Configuration

- **External services NOT yet configured/verified live:**
  1. **PostgreSQL migrations:** No live PostgreSQL server is installed locally. Set `DATABASE_URL` in `backend/.env` and run `alembic upgrade head`.
  2. **Google OAuth 2.0:** Create an OAuth 2.0 Web Client ID in Google Cloud Console, register `http://localhost:3000/auth/callback` (and production domain) as authorized redirect URIs, and set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` in `backend/.env`.
  3. **Email Provider:** Configure `EMAIL_PROVIDER=smtp` plus `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `EMAIL_FROM_ADDRESS` for live email delivery (`console` mode is safe for local dev/test only and fails closed in production).
  4. **Production JWT secret:** Generate a strong ≥32-char `JWT_SECRET_KEY` via AWS Secrets Manager / environment variable before deploying to staging/production.
  5. **Distributed rate limiting:** Current rate limiter is in-memory per process; back with Redis or AWS WAF when scaling horizontally across multiple ECS Fargate tasks.
  6. **Initial Admin bootstrap:** Admin accounts cannot be registered publicly; seed the first admin user via a controlled CLI/DB operation.
  7. **Browser E2E tests:** Live interactive browser tests covering full cookie-authenticated flows, OAuth redirects, and theme switching are still pending.


### 11. Phase 2 Security Audit Remediation (All 8 Findings)

**Date:** 2026-12-30
**Database migrations:** No schema changes or new migrations required (`0001_phase2_auth_and_rbac.py` remains untouched and compatible).

| # | Severity | Finding | Status | Remediation Summary |
| --- | --- | --- | --- | --- |
| 1 | High | Unverified Google OAuth email account linking | **FIXED** | Enforced `claims.get("email_verified") is True` in `backend/app/services/oauth.py` and `identity.email_verified is True` in `upsert_google_oauth_user()` (`backend/app/services/auth.py`). Logs `oauth_google_unverified_email` and returns `403`. |
| 2 | Medium | Missing row-level locking on refresh rotation | **FIXED** | Added `.with_for_update()` to `RefreshToken` query in `rotate_refresh_token()` (`backend/app/services/auth.py`). Compiled dialect test verifies `SELECT ... FOR UPDATE` on PostgreSQL. Live PostgreSQL concurrency contention test not executed locally (no PG server). |
| 3 | Medium | Incomplete auth audit events | **FIXED** | Added `record_audit_event()` for `user_logout`, `session_revoked`, and `oauth_google_failed` (reasons: `missing_state_cookie`, `invalid_state_cookie`, `state_mismatch`, `token_verification_failed`, `oauth_not_configured`) in `backend/app/api/v1/endpoints/auth.py`. |
| 4 | Low | React StrictMode double-callback risk | **FIXED** | Added `claimOAuthCallbackAttempt()` ref guard keyed by `${code}:${state}` in `frontend/src/lib/oauth/callback-guard.ts` and wired it into `frontend/src/app/auth/callback/page.tsx`. |
| 5 | Low | Cookie clearing attributes & discarded OAuth cookie header on error | **FIXED** | Updated `clear_auth_cookies()` and added `clear_oauth_state_cookie()` in `backend/app/api/deps.py` with matching `secure`, `samesite`, `httponly`, `path`, and `domain`. Added `_oauth_error_response()` returning `JSONResponse` with cookie deletion header on failed callbacks. |
| 6 | Low | Missing rate limits on `verify-email` & `oauth/google/callback` | **FIXED** | Added configurable IP-based rate limits in `backend/app/core/config.py` and applied them to `POST /auth/verify-email` and `POST /auth/oauth/google/callback`. |
| 7 | Low | Older unused verification/reset tokens remained valid | **FIXED** | `_create_verification_token()` and `request_password_reset()` in `backend/app/services/auth.py` now mark all prior unused tokens (`used_at IS NULL`) for that user as used before issuing a new token. |
| 8 | Low | Single-process in-memory rate limiter | **DOCUMENTED** | Documented in `docs/SECURITY.md` that production multi-task ECS Fargate deployments require a distributed limiter (Redis or AWS WAF). No Redis infra added in Phase 2. |

#### Remediation Files Changed
- **Backend modified:** `app/core/config.py`, `app/services/oauth.py`, `app/services/auth.py`, `app/api/deps.py`, `app/api/v1/endpoints/auth.py`, `tests/test_auth_and_rbac.py`.
- **Frontend created:** `src/lib/oauth/callback-guard.ts`, `src/lib/oauth/callback-guard.test.ts`.
- **Frontend modified:** `src/app/auth/callback/page.tsx`.
- **Docs modified:** `docs/SECURITY.md`, `PROJECT_REVIEW.md`.

#### Exact Post-Remediation Test Results
- `python -m compileall -q app alembic`: **PASS** (exit `0`)
- `ruff check app tests alembic`: **PASS** (`All checks passed!`)
- `pytest`: **PASS** (`30 passed, 1 warning in 5.67s`)
- `npm run typecheck`: **PASS** (exit `0`)
- `npm run lint`: **PASS** (`✔ No ESLint warnings or errors`)
- `npm run test`: **PASS** (`2 passed (2)`, `6 passed (6)`)
- `npm run build`: **PASS** (`Next.js 15.5.31`, `Compiled successfully in 5.2s`, `13/13` static pages generated)

#### Tests Not Executed & Why
- Live PostgreSQL `SELECT ... FOR UPDATE` concurrent rotation stress test and `alembic upgrade head` / `downgrade -1` — no PostgreSQL server or Docker runtime is installed locally.
- Live Google OAuth callback round-trip against Google Cloud Console — requires production/dev OAuth client credentials.
- Live browser E2E tests (Playwright) — not configured in Phase 2.


---

## Phase 3 — Client & Vendor Profile Management

**Status:** Complete (awaiting explicit approval for Phase 4)
**Date:** 2026-12-30

### 1. Implementation Summary

Implemented privacy-safe **Client Profiles**, comprehensive **Vendor Profiles** (identity, education, experience, subjects, languages, work preferences, portfolio, handwriting/digital samples, availability), a **pluggable Media Storage Abstraction**, a **backend-driven Profile Completion Engine**, and an **Admin-controlled Vendor Verification Workflow** with full audit history. No Phase 4 marketplace discovery, search, or hiring features were implemented.

### 2. Modules Completed

- Module 1: Client Profile Management (private fields, CRUD, photo upload/replace/remove, completion)
- Module 2: Vendor Profile Management (identity, education CRUD, experience, configurable subjects, languages + proficiency, work preferences, portfolio CRUD, handwriting/digital samples CRUD, availability)
- Module 3: Profile Image & File Management (`StorageBackend` protocol, `LocalStorageBackend` ready to swap for S3, MIME/extension/magic-byte validation, size limits, UUID keys, path-traversal protection, owner/ADMIN private retrieval)
- Module 4: Profile Verification Workflow (submit/resubmit, admin paginated queue, approve, reject with mandatory reason, suspend with mandatory reason, immutable `vendor_verification_logs` audit trail)
- Module 5: Backend REST APIs (`/api/v1/client/profile*`, `/api/v1/vendor/profile*`, `/api/v1/media*`, `/api/v1/admin/vendor-verifications*`)
- Module 6: Responsive Frontend Profile Routes (2 client routes + 7 vendor routes reusing Phase 1 design system, dark/light themes, `RoleGuard`, skeletons, empty states, toasts)
- Module 7: Backend-Driven Profile Completion Engine (5 client criteria, 10 vendor criteria; never auto-verifies)
- Module 8: Security & Authorization (strict role isolation, IDOR checks, anti-mass-assignment, suspended vendor restrictions, upload rate limiting)
- Module 9: Automated Tests (Phase 1 + Phase 2 + Phase 3 regressions)
- Module 10: Documentation (`PROFILE_ARCHITECTURE.md`, `API_DOCUMENTATION.md`, `DATABASE_SCHEMA.md`, `SECURITY.md`, `backend/.env.example`, `README.md`, `PROJECT_REVIEW.md`)

### 3. Files Created / Modified

- **Backend created:** `app/models/profile.py`, `alembic/versions/0002_phase3_profiles_media_verification.py`, `app/services/storage.py`, `app/services/profile_completion.py`, `app/services/profiles.py`, `app/schemas/profile.py`, `app/api/v1/endpoints/media.py`, `app/api/v1/endpoints/client_profile.py`, `app/api/v1/endpoints/vendor_profile.py`, `app/api/v1/endpoints/admin_verifications.py`, `tests/test_phase3_profiles.py`.
- **Backend modified:** `requirements.txt` (added `python-multipart>=0.0.12,<1.0.0`), `app/core/config.py`, `app/models/__init__.py`, `app/api/v1/router.py`, `.env.example`.
- **Frontend created:** `src/lib/api/profiles.ts`, `src/lib/api/profiles.test.ts`, `src/components/profiles/{completion-card,status-badge,profile-shell}.tsx`, `src/app/client/profile/{page,edit/page}.tsx`, `src/app/vendor/profile/{page,edit/page,education/page,portfolio/page,samples/page,availability/page,verification/page}.tsx`.
- **Frontend modified:** `src/lib/api/client.ts` (FormData header handling), `src/components/shared/dashboard-placeholder.tsx` (profile navigation links).
- **Docs created/modified:** `docs/PROFILE_ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `README.md`, `PROJECT_REVIEW.md`.

### 4. Database Tables & Migration

- Migration: `backend/alembic/versions/0002_phase3_profiles_media_verification.py` (revises `0001_phase2_auth_and_rbac`, fully reversible `downgrade()`).
- Tables (9): `media_files`, `client_profiles`, `vendor_profiles`, `vendor_educations`, `vendor_subjects`, `vendor_languages`, `vendor_portfolio_items`, `vendor_samples`, `vendor_verification_logs`.
- All raw file bytes remain external to PostgreSQL; only metadata and storage keys are persisted.

### 5. Exact Test Results (Phase 1 + Phase 2 + Phase 3)

- **Backend (`backend/`):**
  - `python -m compileall -q app alembic`: **PASS** (exit `0`)
  - `ruff check app tests alembic`: **PASS** (`All checks passed!`)
  - `pytest`: **PASS** (`33 passed, 1 warning in 8.38s`)
    - Warning: `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`
- **Frontend (`frontend/`):**
  - `npm run typecheck` (`tsc --noEmit`): **PASS** (exit `0`)
  - `npm run lint` (`next lint`): **PASS** (`✔ No ESLint warnings or errors`)
  - `npm run test` (`vitest run`): **PASS** (`3 passed (3)`, `8 passed (8)` in `1.26s`)
  - `npm run build` (`next build`): **PASS** (`Next.js 15.5.31`, `Compiled successfully in 7.7s`, `22/22` static pages generated)

### 6. Security Audit Highlights

- Secret/storage/XSS scan across `backend/app` and `frontend/src`: **0 unsafe usages found.**
- Role isolation verified: `CLIENT` ↔ `VENDOR` cross-access returns `403`.
- IDOR protection verified: users cannot read/delete others' private media or modify others' education/portfolio/sample records.
- Anti-mass-assignment verified: vendor sending `status: "VERIFIED"` on profile creation is ignored (`INCOMPLETE` assigned by backend).
- Upload validation verified: `.exe` rejected, spoofed PNG magic bytes rejected, valid PNG/PDF accepted with `X-Content-Type-Options: nosniff`.
- Admin verification verified: non-admin blocked (`403`), mandatory rejection/suspension reasons enforced, full immutable audit trail recorded, suspended vendors blocked (`403`) from edits & resubmissions.

### 7. Known Limitations & Remaining Manual Configuration

- **Live PostgreSQL migrations:** `alembic upgrade head` (including `0002_phase3_profiles_media`) has not been executed locally (no PostgreSQL server installed).
- **AWS S3 backend:** `STORAGE_BACKEND=s3` returns `503` until implemented with real bucket, IAM task role, KMS key, and presigned URLs in a deployment phase.
- **Browser E2E tests:** Interactive Playwright/RTL tests for multipart uploads, confirmations, and theme toggles are still pending.
- **Admin UI:** Backend verification APIs are complete; a full admin staff dashboard is intentionally deferred per scope.
- **Remember:** Do not commit `backend/storage_uploads/` if local uploads are tested manually (add to `.gitignore` if needed).


---

## Phase 4 — Writer Marketplace & Discovery

**Status:** Complete (awaiting explicit approval for Phase 5)
**Date:** 2026-12-30

### 1. Implementation Summary

Built the public writer discovery marketplace (`/writers`), detailed public writer profile pages (`/writers/[vendor_id]`), vendor marketplace visibility settings (`/vendor/profile/visibility`), rate-limited public discovery APIs with search/filters/sorting/pagination, and strict public/private data separation. No Phase 5 pricing engine, ratings, reviews, hiring, or payment features were implemented.

### 2. Files Created / Modified

- **Backend created:** `alembic/versions/0003_phase4_marketplace_visibility.py`, `app/schemas/writers.py`, `app/api/v1/endpoints/writers.py`, `tests/test_phase4_marketplace.py`.
- **Backend modified:** `app/core/config.py`, `app/models/profile.py`, `app/api/v1/endpoints/vendor_profile.py`, `app/api/v1/router.py`.
- **Frontend created:** `src/lib/api/writers.ts`, `src/lib/api/writers.test.ts`, `src/components/writers/writer-card.tsx`, `src/app/writers/page.tsx`, `src/app/writers/[vendor_id]/page.tsx`, `src/app/vendor/profile/visibility/page.tsx`.
- **Frontend modified:** `src/components/layouts/public-layout.tsx`, `src/components/profiles/profile-shell.tsx`.
- **Docs created/modified:** `docs/MARKETPLACE_ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `README.md`, `PROJECT_REVIEW.md`.

### 3. Database Changes & Migration

- Migration: `backend/alembic/versions/0003_phase4_marketplace_visibility.py` (revises `0002_phase3_profiles_media`, fully reversible `downgrade()`).
- Added `vendor_profiles.is_publicly_visible` (`Boolean`, default `true`) and `vendor_profiles.public_sections` (`JSON`, all 9 sections default `true`).
- Added indexes: `ix_vendor_profiles_public_discovery (is_publicly_visible, status, is_available)`, `ix_vendor_subjects_subject`, `ix_vendor_languages_language`.

### 4. API Endpoints Added

- `GET /api/v1/writers` (search, multi-filter, sort with deterministic `id.asc()` tie-breaker, pagination `page_size <= 48`, rate-limited)
- `GET /api/v1/writers/filters`
- `GET /api/v1/writers/{vendor_id}`
- `GET /api/v1/writers/media/{media_id}` (`PUBLIC` media for discoverable non-suspended vendors only)
- `GET /api/v1/vendor/profile/visibility` (`VENDOR` only)
- `PUT /api/v1/vendor/profile/visibility` (`VENDOR` + CSRF + ownership checks; syncs attached media visibility)

### 5. Search, Filter & Security Highlights

- Case-insensitive partial search across name, headline, bio, experience, subjects, languages, and education (`qualification`, `degree_course`, `field_of_study`).
- Combined filters: `subject`, `language`, `work_type`, `min_experience`, `max_experience`, `availability`, `verified`, `qualification`, `degree_course` (no fake prices or ratings).
- `selectinload()` avoids N+1 queries.
- Strict public schemas omit `user_id`, email, phone, rejection notes, and audit logs.
- Hidden (`is_publicly_visible=False`) and `SUSPENDED` vendors excluded from discovery and return `404` on detail and public media endpoints.
- IP rate limiting enforced (`429` verified in pytest).

### 6. Exact Test Results (Phase 1–4)

- **Backend (`backend/`):**
  - `python -m compileall -q app alembic`: **PASS** (exit `0`)
  - `ruff check app tests alembic`: **PASS** (`All checks passed!`)
  - `pytest`: **PASS** (`36 passed, 1 warning in 15.45s`)
    - Warning: `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`
- **Frontend (`frontend/`):**
  - `npm run typecheck` (`tsc --noEmit`): **PASS** (exit `0`)
  - `npm run lint` (`next lint`): **PASS** (`✔ No ESLint warnings or errors`)
  - `npm run test` (`vitest run`): **PASS** (`4 passed (4)`, `10 passed (10)` in `2.21s`)
  - `npm run build`: **PASS** (`Next.js 15.5.31`, `Compiled successfully in 8.9s`, `24/24` static pages generated + dynamic `/writers/[vendor_id]`)

### 7. Known Limitations & Pending Manual Steps

- **Live PostgreSQL migrations:** `alembic upgrade head` (including `0003_phase4_marketplace`) has not been executed locally (no PostgreSQL server installed).
- **AWS S3 media serving:** Local storage backend is active for dev/test; S3 presigned URLs belong to cloud deployment setup.
- **Browser E2E tests:** Interactive Playwright/RTL tests for search/filter URL sync, mobile filter drawer, and visibility toggling are still pending.
- **Full-text search scaling:** Uses portable SQL `ILIKE` + indexed `EXISTS` subqueries; PostgreSQL `tsvector`/GIN full-text indexes can be added when catalog size warrants it.


---

## Phase 5 — Pricing & Quotation Engine

**Status:** Complete (awaiting explicit approval for Phase 6)
**Date:** 2026-12-30

### 1. Implementation Summary

Implemented the server-side **Decimal Pricing & Quotation Engine**, writer-specific service pricing management, client quotation request & versioned quote lifecycle, immutable pricing snapshots, admin platform pricing policy control center (with separate `WRITER_QUOTATION` and future-ready `NOTES_MARKETPLACE` scopes), and responsive frontend dashboards. No payment gateway, payout processing, full order management, chat, file delivery, Notes Marketplace, or reviews/ratings were implemented.

### 2. Modules Completed

- Centralized Decimal Pricing Calculation Engine (`FIXED`, `PER_PAGE`, `PER_WORD`, `PER_HOUR`, `CUSTOM_QUOTE`; `ROUND_HALF_UP` to `0.01`, zero float arithmetic)
- Writer Pricing Management (`/vendor/pricing`, `/api/v1/vendor/pricing*`)
- Client Quotation Request & Comparison Workflow (`/client/quotations*`, `/api/v1/client/quotations*`)
- Vendor Quotation Management (`/vendor/quotations`, `/api/v1/vendor/quotations*`)
- Admin Pricing Control Center (`/admin/pricing`, `/api/v1/admin/pricing*`, `/api/v1/admin/quotations*`)
- Future Notes Marketplace compatibility via isolated `policy_scope` (`WRITER_QUOTATION` vs `NOTES_MARKETPLACE`)

### 3. Files Created / Modified

- **Backend created:** `app/models/pricing.py`, `alembic/versions/0004_phase5_pricing_and_quotations.py`, `app/services/pricing_engine.py`, `app/services/pricing.py`, `app/schemas/pricing.py`, `app/api/v1/endpoints/pricing.py`, `app/api/v1/endpoints/quotations.py`, `app/api/v1/endpoints/admin_pricing.py`, `tests/test_phase5_pricing.py`.
- **Backend modified:** `app/core/config.py`, `app/models/__init__.py`, `app/api/v1/router.py`, `.env.example`.
- **Frontend created:** `src/lib/api/pricing.ts`, `src/lib/api/pricing.test.ts`, `src/app/vendor/pricing/page.tsx`, `src/app/vendor/quotations/page.tsx`, `src/app/client/quotations/page.tsx`, `src/app/client/quotations/new/page.tsx`, `src/app/client/quotations/[request_id]/page.tsx`, `src/app/admin/pricing/page.tsx`.
- **Frontend modified:** `src/components/profiles/profile-shell.tsx`, `src/components/shared/dashboard-placeholder.tsx`, `src/app/writers/[vendor_id]/page.tsx`.
- **Docs created/modified:** `docs/PRICING_ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `README.md`, `PROJECT_REVIEW.md`.

### 4. Database Migration Details

- Migration: `backend/alembic/versions/0004_phase5_pricing_and_quotations.py` (revises `0003_phase4_marketplace`, fully reversible `downgrade()`).
- Tables (7): `service_categories`, `platform_pricing_policies`, `pricing_audit_logs`, `vendor_service_pricings`, `quotation_requests`, `quotations`, `quotation_status_history`.
- All monetary columns use `Numeric(12, 2)` / `Numeric(5, 2)` with non-negative and bound `CHECK` constraints.

### 5. Security Controls

- Strict server-side Decimal pricing calculation (frontend totals never trusted).
- Immutable `pricing_snapshot` JSON saved on every quotation; editing vendor pricing or platform commission never mutates historical quotes.
- Ownership & RBAC isolation across client, vendor, and admin routes.
- Row-locked `SELECT ... FOR UPDATE` on quotation accept/reject/revise/cancel transitions.
- Expiry enforcement rejects accepting overdue quotes (`409`) and marks them `EXPIRED`.
- Idempotency key deduplication on `POST /client/quotations` + IP/user rate limits.
- Immutable audit trails (`pricing_audit_logs` and `quotation_status_history`).

### 6. Exact Test Results (Phase 1–5)

- **Backend (`backend/`):**
  - `python -m compileall -q app alembic`: **PASS** (exit `0`)
  - `ruff check app tests alembic`: **PASS** (`All checks passed!`)
  - `pytest`: **PASS** (`39 passed, 1 warning in 19.42s`)
    - Warning: `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`
- **Frontend (`frontend/`):**
  - `npm run typecheck` (`tsc --noEmit`): **PASS** (exit `0`)
  - `npm run lint` (`next lint`): **PASS** (`✔ No ESLint warnings or errors`)
  - `npm run test` (`vitest run`): **PASS** (`5 passed (5)`, `12 passed (12)` in `3.69s`)
  - `npm run build`: **PASS** (`Next.js 15.5.31`, `Compiled successfully in 11.4s`, `29/29` static pages generated + dynamic `/client/quotations/[request_id]` & `/writers/[vendor_id]`)

### 7. Known Limitations & Pending Manual Steps

- **Live PostgreSQL migrations & locking:** `alembic upgrade head` (`0001` → `0004`) and live PostgreSQL `SELECT ... FOR UPDATE` contention have not been executed locally (no PostgreSQL server installed).
- **Distributed rate limiting:** In-memory rate limiter remains single-process; back with Redis/AWS WAF for multi-task ECS scaling.
- **No payment processing:** Accepted quotations persist `accepted_quote_id` cleanly as the handoff for future Phase 6 Order Management & Payments.


---

## Phase 6 — Order Management System (Implemented)

**Baseline commit:** `1141764 feat(phase-5): implement pricing and quotation engine`  
**Status:** Complete (uncommitted locally; pending review before commit/push)

### 1. Implementation Summary
Implemented the full Phase 6 Order Management System integrated directly with Phase 5 quotations:
- Atomic, idempotent quote-to-order creation inside `accept_quote` (`backend/app/api/v1/endpoints/quotations.py`) with DB-level `UNIQUE` constraints on `orders.accepted_quotation_id`, `orders.quotation_request_id`, `orders.order_number`, and `orders.conversation_reference_id`.
- Centralized actor-role state machine (`ALLOWED_TRANSITIONS`) covering `CONFIRMED`, `AWAITING_MATERIAL`, `MATERIAL_PICKUP_SCHEDULED`, `MATERIAL_IN_TRANSIT`, `MATERIAL_RECEIVED`, `IN_PROGRESS`, `SUBMITTED`, `REVISION_REQUESTED`, `COMPLETED`, `CANCEL_REQUESTED`, `CANCELLED`, and `DISPUTED`.
- Immutable `requirements_snapshot`, `pricing_snapshot`, `order_status_history`, and `order_logistics_history`.
- Client (`/client/orders`, `/client/orders/[order_id]`), Vendor (`/vendor/orders`, `/vendor/orders/[order_id]`), and Admin (`/admin/orders`, `/admin/orders/[order_id]`) dashboards with dark/light theme support, responsive layouts, search/status filtering, timelines, milestones, deadline change approvals, cancellation requests, disputes, and physical material pickup coordination.
- Phase 7 communication integration hooks (`conversation_reference_id` and `conversation_channels`) with no chat implementation in Phase 6.

### 2. Database Migration
- Added reversible Alembic migration `backend/alembic/versions/0005_phase6_order_management.py` (`revision = "0005_phase6_orders"`, `down_revision = "0004_phase5_pricing"`).
- Tables added: `orders`, `order_status_history`, `order_milestones`, `order_deadline_changes`, `order_cancellation_requests`, `order_disputes`, `order_logistics`, `order_logistics_history`, `order_internal_notes`.
- Previously applied migrations (`0001`–`0004`) were **not** modified.

### 3. API Endpoints Added
- Client: `GET /api/v1/client/orders`, `GET /api/v1/client/orders/{order_id}`, `POST .../confirm-completion`, `POST .../request-revision`, `POST .../cancel-request`, `POST .../disputes`, `POST .../deadline-requests/{change_id}/review`, `PUT .../logistics`.
- Vendor: `GET /api/v1/vendor/orders`, `GET /api/v1/vendor/orders/{order_id}`, `POST .../start`, `POST .../progress`, `POST .../milestones`, `PATCH .../milestones/{milestone_id}`, `POST .../submit`, `POST .../respond-revision`, `POST .../cancel-request`, `POST .../deadline-requests`, `POST .../disputes`.
- Admin: `GET /api/v1/admin/orders` (with `AdminOrderStats` and `overdue` filter), `GET /api/v1/admin/orders/{order_id}`, `POST .../status` (mandatory reason), `POST .../internal-notes`, `POST .../cancellations/{request_id}/review`, `POST .../disputes/{dispute_id}/resolve`, `POST .../deadline-requests/{change_id}/review`, `PUT .../logistics`.

### 4. Security Controls Verified
- Strict `require_roles` RBAC and object-level ownership checks (`404` cross-user, `403` wrong role).
- `X-CSRF-Token` double-submit protection on all mutations.
- Separate Pydantic response schemas: `order_internal_notes` and `OrderDispute.admin_notes` are omitted from client/vendor responses.
- Vendor logistics responses redact `pickup_address`, `pickup_contact_name`, and `pickup_contact_phone` until logistics status reaches active physical handling (`SCHEDULED` onward).
- Static scan across `backend/app` and `frontend/src`: zero insecure `localStorage`/`sessionStorage`/`dangerouslySetInnerHTML`/AWS key patterns found.

### 5. Exact Test Results
- **Backend (`backend/`)**:
  - `python -m compileall -q app alembic` → exit `0`
  - `ruff check app tests alembic` → `All checks passed!` (exit `0`)
  - `pytest -q` → **`43 passed, 1 warning in 35.23s`** (exit `0`)
    - `tests/test_auth_and_rbac.py` (20 passed)
    - `tests/test_config.py` (4 passed)
    - `tests/test_health.py` (2 passed)
    - `tests/test_phase3_profiles.py` (3 passed)
    - `tests/test_phase4_marketplace.py` (3 passed)
    - `tests/test_phase5_pricing.py` (3 passed)
    - `tests/test_phase6_orders.py` (4 passed)
    - `tests/test_security_and_errors.py` (4 passed)
- **Frontend (`frontend/`)**:
  - `npm run typecheck` (`tsc --noEmit`) → exit `0`
  - `npm run lint` (`next lint`) → `No ESLint warnings or errors` (exit `0`)
  - `npm run test` (`vitest run`) → **`6 passed (6)` test files, `14 passed (14)` tests** (exit `0`)
  - `npm run build` (`next build`) → **`Generating static pages (32/32)`**, exit `0`

### 6. Known Limitations & Pending Manual Verification
- **Live PostgreSQL not executed locally:** Neither PostgreSQL server nor Docker is installed in this environment. Automated tests ran against in-memory SQLite using portable SQLAlchemy 2.0 types (`Uuid(as_uuid=True)`, `Numeric(12, 2)`). Run `alembic upgrade head` and verify `SELECT ... FOR UPDATE` concurrency behavior against a live PostgreSQL instance in staging/production.
- **No Phase 7+ features:** Chat messaging, order file delivery/uploads, payment collection, refunds, payouts, Notes Marketplace, reviews/ratings, and live GPS tracking remain intentionally unimplemented.
- **Browser E2E testing pending:** Full interactive browser verification across dark/light themes and mobile viewports remains a manual check.
- **Non-blocking warnings:** `StarletteDeprecationWarning` (httpx/TestClient) and Next.js 15 `next lint` deprecation notice.

### 7. Files Created & Modified (Phase 6)
**Created:**
- `backend/app/models/order.py`
- `backend/alembic/versions/0005_phase6_order_management.py`
- `backend/app/schemas/order.py`
- `backend/app/services/orders.py`
- `backend/app/api/v1/endpoints/orders.py`
- `backend/app/api/v1/endpoints/admin_orders.py`
- `backend/tests/test_phase6_orders.py`
- `frontend/src/lib/api/orders.ts`
- `frontend/src/lib/api/orders.test.ts`
- `frontend/src/components/orders/order-status-badge.tsx`
- `frontend/src/components/orders/order-timeline.tsx`
- `frontend/src/app/client/orders/page.tsx`
- `frontend/src/app/client/orders/[order_id]/page.tsx`
- `frontend/src/app/vendor/orders/page.tsx`
- `frontend/src/app/vendor/orders/[order_id]/page.tsx`
- `frontend/src/app/admin/orders/page.tsx`
- `frontend/src/app/admin/orders/[order_id]/page.tsx`
- `docs/ORDER_MANAGEMENT_ARCHITECTURE.md`

**Modified:**
- `backend/app/models/__init__.py`
- `backend/app/api/v1/endpoints/quotations.py`
- `backend/app/api/v1/router.py`
- `frontend/src/components/profiles/profile-shell.tsx`
- `frontend/src/components/shared/dashboard-placeholder.tsx`
- `docs/DATABASE_SCHEMA.md`
- `docs/API_DOCUMENTATION.md`
- `docs/SECURITY.md`
- `README.md`
- `PROJECT_REVIEW.md`


---

## Phase 7 — Secure Chat & File Management (Implemented)

**Status:** Complete (uncommitted locally; pending review before commit/push)

### 1. Features Implemented
- Order-linked messaging across three isolated channels: `CLIENT_VENDOR_ADMIN_GROUP`, `ADMIN_CLIENT`, and `ADMIN_VENDOR`, linked to Phase 6 `Order.conversation_reference_id`.
- Immutable message history for clients/vendors (no silent edit/delete); controlled admin moderation (`is_moderated`, mandatory `moderation_reason`) and conversation locking/unlocking with immutable `chat_audit_events`.
- Per-participant read/unread tracking via `order_conversation_read_states`.
- Authenticated REST polling fallback (15s interval, paused when tab is hidden, manual refresh button) instead of claiming multi-task WebSockets work without a Redis pub/sub broker.
- Secure private order file management extending Phase 3 `StorageBackend`: extension + MIME + magic-byte validation, configurable size limit, UUID-based `storage_key` (never exposed in API), duplicate filename versioning (`v1`, `v2`, …), SHA-256 checksums, and safe download headers (`Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`).
- Honest malware scanning hook (`MalwareScanner` protocol + `UnconfiguredMalwareScanner` + `ClamAVSocketScanner`): unscanned files remain `PENDING_SCAN` (`scan_engine="unconfigured"`), and downloads are blocked (`403`) unless `CLEAN` (or explicit non-production dev opt-in).
- Admin internal notes (`order_internal_notes`) remain strictly separate and are never returned by any chat endpoint.
- Reusable `OrderChatPanel` embedded into `/client/orders/[order_id]`, `/vendor/orders/[order_id]`, and `/admin/orders/[order_id]`.

### 2. Database Migration
- Added reversible Alembic migration `backend/alembic/versions/0006_phase7_chat_and_files.py` (`revision = "0006_phase7_chat_files"`, `down_revision = "0005_phase6_orders"`).
- Tables added: `order_conversations`, `order_messages`, `order_conversation_read_states`, `order_file_records`, `chat_audit_events`.
- Previously applied migrations (`0001`–`0005`) were **not** modified.

### 3. API Endpoints Added
- `GET /api/v1/orders/{order_id}/conversations`
- `GET /api/v1/conversations/{conversation_id}/messages`
- `POST /api/v1/conversations/{conversation_id}/messages`
- `POST /api/v1/conversations/{conversation_id}/read`
- `POST /api/v1/conversations/{conversation_id}/files`
- `GET /api/v1/conversations/{conversation_id}/files`
- `GET /api/v1/order-files/{file_id}/download`
- `POST /api/v1/admin/messages/{message_id}/moderate`
- `POST /api/v1/admin/conversations/{conversation_id}/lock`
- `GET /api/v1/admin/orders/{order_id}/chat-audit`

### 4. Exact Test & Regression Results
- **Backend (`backend/`)**:
  - `python -m compileall -q app alembic` → exit `0`
  - `ruff check app tests alembic` → `All checks passed!` (exit `0`, after fixing 1 import blank line in `0006_phase7_chat_and_files.py`)
  - `pytest -q` → **`45 passed, 2 warnings in 51.31s`** (exit `0`) — includes all Phase 1–6 regression suites plus 2 new comprehensive suites in `tests/test_phase7_chat_and_files.py`.
- **Frontend (`frontend/`)**:
  - `npm run typecheck` (`tsc --noEmit`) → exit `0` (after adding `lastMsg` guard in `order-chat-panel.tsx`)
  - `npm run lint` (`next lint`) → `No ESLint warnings or errors` (exit `0`)
  - `npm run test` (`vitest run`) → **`7 passed (7)` test files, `17 passed (17)` tests** (exit `0`), including `src/lib/api/chat.test.ts`.
  - `npm run build` (`next build`) → **`Generating static pages (32/32)`**, exit `0`.
- **Static security scan:** Zero insecure `localStorage`/`sessionStorage`/`dangerouslySetInnerHTML`/AWS key patterns found across `backend/app` and `frontend/src`.

### 5. Known Limitations & Pending Manual Setup
- **PostgreSQL live validation pending:** Tests ran on in-memory SQLite (no local PostgreSQL/Docker). Run `alembic upgrade head` against PostgreSQL before deployment.
- **ClamAV not installed locally:** `MALWARE_SCAN_ENABLED=false` by default; files stay `PENDING_SCAN` and downloads are blocked (`403`) unless `CLEAN` (or explicit non-production opt-in). Deploy ClamAV (`clamd`) and configure `MALWARE_SCAN_ENABLED=true`, `MALWARE_SCAN_HOST`, `MALWARE_SCAN_PORT` in production.
- **S3 backend not yet wired:** `STORAGE_BACKEND=local` is used for dev/tests; `STORAGE_BACKEND=s3` returns `503` until AWS S3 credentials/bucket wiring is completed.
- **Real-time polling:** Multi-task WebSockets are intentionally deferred until a Redis pub/sub broker or API Gateway WebSockets is provisioned.
- **Browser E2E check pending:** Full interactive verification across dark/light themes and mobile viewports remains manual.

### 6. Required Environment Variables (New in Phase 7)
`CHAT_MAX_MESSAGE_LENGTH`, `MAX_ORDER_ATTACHMENT_BYTES`, `RATE_LIMIT_CHAT_SEND_MAX`, `RATE_LIMIT_CHAT_SEND_WINDOW_SECONDS`, `RATE_LIMIT_ORDER_UPLOAD_MAX`, `RATE_LIMIT_ORDER_UPLOAD_WINDOW_SECONDS`, `MALWARE_SCAN_ENABLED`, `MALWARE_SCAN_HOST`, `MALWARE_SCAN_PORT`, `FILE_ALLOW_UNSCANNED_DOWNLOADS`.

### 7. Files Created & Modified (Phase 7)
**Created:**
- `backend/app/models/chat.py`
- `backend/alembic/versions/0006_phase7_chat_and_files.py`
- `backend/app/schemas/chat.py`
- `backend/app/services/malware_scanner.py`
- `backend/app/services/chat.py`
- `backend/app/api/v1/endpoints/chat.py`
- `backend/tests/test_phase7_chat_and_files.py`
- `frontend/src/lib/api/chat.ts`
- `frontend/src/lib/api/chat.test.ts`
- `frontend/src/components/chat/order-chat-panel.tsx`
- `docs/CHAT_ARCHITECTURE.md`
- `docs/FILE_MANAGEMENT_ARCHITECTURE.md`

**Modified:**
- `backend/app/core/config.py`
- `backend/app/models/__init__.py`
- `backend/app/services/storage.py`
- `backend/app/api/v1/router.py`
- `frontend/src/app/client/orders/[order_id]/page.tsx`
- `frontend/src/app/vendor/orders/[order_id]/page.tsx`
- `frontend/src/app/admin/orders/[order_id]/page.tsx`
- `docs/DATABASE_SCHEMA.md`
- `docs/API_DOCUMENTATION.md`
- `docs/SECURITY.md`
- `docs/ENVIRONMENT_VARIABLES.md`
- `README.md`
- `PROJECT_REVIEW.md`


---

## Sections 15 & 16 — Writer Workload Capacity & Smart Marketplace Sorting (Implemented)

**Status:** Complete (uncommitted locally; pending review before commit/push)

### 1. Writer Workload & Capacity Restrictions (Section 15)
- Centralized service [capacity.py](backend/app/services/capacity.py) enforcing `MAX_ACTIVE_ORDERS = 3` (hard platform limit).
- Active orders count every status except `COMPLETED` and `CANCELLED` (`DISPUTED` continues counting until resolved to a terminal state).
- Deadline-dependent & complexity-aware checks:
  - `active_order_count >= 3` → `MAX_CAPACITY_REACHED` (`409 Conflict`).
  - `not is_available` → `WRITER_UNAVAILABLE`.
  - `overdue_order_count >= 2` with proposed deadline within 48h → `OVERDUE_ORDERS_BLOCK`.
  - `active_order_count >= 2` + `ADVANCED`/`EXPERT` complexity + overlapping deadline within 24h → `DEADLINE_CONFLICT_COMPLEXITY`.
- Integrated directly into `create_order_from_accepted_quotation()` (`backend/app/services/orders.py`) under PostgreSQL row-level locking (`lock_vendor_for_capacity` using `SELECT ... FOR UPDATE` on `vendor_profiles`).
- Added endpoints:
  - `GET /api/v1/vendor/orders/capacity` (vendor dashboard metrics: active count, max capacity, available slots, overdue count, upcoming deadlines, availability label, acceptance status)
  - `GET /api/v1/admin/writers/{vendor_id}/capacity` (admin inspection)
  - `POST /api/v1/admin/writers/{vendor_id}/capacity-override-audit` (documented exceptional override audit logging with mandatory min-10-char justification into `auth_audit_events`)
- Vendor dashboard (`/vendor/orders`) updated with live capacity metrics cards, availability badge, upcoming deadline display, and rejection notice.

### 2. Smart Writer Marketplace Availability Sorting (Section 16)
- Updated `GET /api/v1/writers` to default to `sort="availability"` using a single grouped query (`get_bulk_active_order_counts`, no N+1 queries).
- Priority ranking: `0 active` → `1 active` → `2 active` → `3 active (full capacity)` → `unavailable`. Deterministic secondary tie-breaker: verified first, higher experience, `id ASC`.
- Busy and full-capacity writers remain visible and clearly marked `Limited Availability` / `Currently Unavailable` on `WriterCard`.
- Public schemas (`PublicWriterCard`, `PublicWriterDetail`) expose only `availability_label` and `can_accept_new_orders`—never exact order counts, client details, or deadlines.

### 3. Exact Test Results
- **Backend:** `compileall` exit `0`, `ruff check app tests alembic` → `All checks passed!` (exit `0`), `pytest -q` → **`47 passed, 2 warnings in 54.78s`** (includes new `tests/test_capacity_and_sorting.py`).
- **Frontend:** `npm run typecheck` exit `0`, `npm run lint` → `No ESLint warnings or errors` (exit `0`), `npm run test` → **`7 passed (7)` files / `17 passed (17)` tests**, `npm run build` → **`Generating static pages (32/32)`**, exit `0`.

### 4. Limitations
- Live PostgreSQL `SELECT ... FOR UPDATE` concurrency verification remains pending (automated tests ran on in-memory SQLite).
- No Git commit or push was executed.


---

## Phase 7 Final Audit Remediation (Completed)

**Status:** Complete (uncommitted locally; pending review before commit/push)

### 1. Exact Fixes Applied
1. **Admin capacity route & audit-only override clarification** (`backend/app/api/v1/endpoints/admin_orders.py`):
   - Verified and documented exact registered paths:
     - `GET /api/v1/vendor/orders/capacity`
     - `GET /api/v1/admin/orders/writers/{vendor_id}/capacity`
     - `POST /api/v1/admin/orders/writers/{vendor_id}/capacity-override-audit`
   - Added `404 Not Found` check when `VendorProfile` does not exist on both admin endpoints.
   - Kept override functionality strictly **audit-only** (no 3-order limit bypass). Updated response to `status="audit_recorded_only"`, `override_executed=false`, `capacity_limit_enforced=true`, with event type `ADMIN_CAPACITY_OVERRIDE_REQUEST_LOGGED` and `outcome="AUDIT_ONLY"`.
   - Fixed `AuthAuditEvent` bug caught by the new API-level test: replaced invalid `reason=` kwarg with `metadata_json={...}`.
2. **Atomic quotation acceptance & rollback** (`backend/app/api/v1/endpoints/quotations.py`):
   - Acquired `lock_vendor_for_capacity(db, req_obj.vendor_profile_id)` and executed `evaluate_writer_capacity(...)` **before** mutating `quote.status`, `req_obj.status`, `req_obj.accepted_quote_id`, or recording quotation status history.
   - Added explicit `db.rollback()` on rejection and inside `try / except` around mutation + `create_order_from_accepted_quotation(...)` + `db.commit()`.
3. **API-level integration test** (`backend/tests/test_capacity_and_sorting.py`):
   - Added `test_api_fourth_order_rejected_atomically_and_admin_endpoints` verifying `409 Conflict` (`MAX_CAPACITY_REACHED`), `quote.status == "PENDING"`, `req_obj.status == "QUOTED"`, `req_obj.accepted_quote_id is None`, exactly 3 orders remaining, 0 `ACCEPTED` status-history entries committed, `404` for unknown `vendor_id`, and audit-only override response fields.
4. **Medium/Low fixes:**
   - Replaced deprecated `HTTP_422_UNPROCESSABLE_ENTITY` with `HTTP_422_UNPROCESSABLE_CONTENT` in `backend/app/services/chat.py`.
   - Added `fileInputRef` reset in `frontend/src/components/chat/order-chat-panel.tsx` so native `<input type="file">` clears after successful upload.
   - Documented `sort="availability"` in-memory scaling limitation in `docs/MARKETPLACE_ARCHITECTURE.md`.

### 2. Exact Verification Results
- **Backend (`backend/`):**
  - `python -m compileall -q app alembic` → exit `0`
  - `ruff check app tests alembic` → `All checks passed!` (exit `0`)
  - `pytest -q` → **`48 passed, 1 warning in 40.51s`** (exit `0`)
- **Frontend (`frontend/`):**
  - `npm run typecheck` (`tsc --noEmit`) → exit `0`
  - `npm run lint` (`next lint`) → `No ESLint warnings or errors` (exit `0`)
  - `npm run test` (`vitest run`) → **`7 passed (7)` files, `17 passed (17)` tests** (exit `0`)
  - `npm run build` (`next build`) → **`Generating static pages (32/32)`**, exit `0`

### 3. Remaining Limitations (Unverified Locally)
- Live PostgreSQL `SELECT ... FOR UPDATE` row-locking concurrency has **not** been executed locally (tests ran on in-memory SQLite).
- Live ClamAV (`clamd`) malware scanning has **not** been executed locally (`MALWARE_SCAN_ENABLED=false`).
- AWS S3 storage backend is not yet wired (`STORAGE_BACKEND=s3` returns `503`).
- No Git commit or push was executed.


---

## Phase 7 Final Security Remediation — Read State, File Versioning & Storage Consistency

**Status:** Complete (uncommitted locally; pending review before commit/push)

### 1. Fixes Implemented
1. **Read-state validation (`backend/app/api/v1/endpoints/chat.py`):**
   - `mark_conversation_read()` rejects nonexistent or cross-conversation `last_read_message_id` with `400 Bad Request` before inserting/updating `OrderConversationReadState`. `null` remains supported.
2. **Concurrent file version allocation (`backend/app/models/chat.py`, `backend/app/services/chat.py`, `backend/alembic/versions/0007_phase7_file_version_unique.py`):**
   - Added reversible migration `0007_phase7_file_version_uq` (revising `0006_phase7_chat_files`) creating `uq_order_files_order_cat_name_version` on `(order_id, category, original_filename, version_number)`.
   - Added `lock_order_for_file_versioning(db, order_id)` (`SELECT id FROM orders WHERE id = :id FOR UPDATE` on PostgreSQL only) covering both `next_file_version(...)` and `OrderFileRecord` insertion.
   - `IntegrityError` rolls back, cleans up the orphaned upload key, and returns `409 Conflict` without overwriting existing records.
3. **Storage/database failure consistency (`backend/app/api/v1/endpoints/chat.py`):**
   - After `storage.save(storage_key, data)`, DB insert + `record_chat_audit(...)` + `db.commit()` run inside one transaction. On any failure, `db.rollback()` executes and best-effort `storage.delete(storage_key)` deletes only the newly created UUID object; cleanup errors are logged via `logger.warning(...)` without masking the original exception.

### 2. Tests Added & Exact Results
- Added `test_read_state_validation_and_storage_cleanup_on_db_failure` in `backend/tests/test_phase7_chat_and_files.py`.
- **Backend:** `compileall` exit `0`, `ruff check app tests alembic` → `All checks passed!` (exit `0`), `pytest -q` → **`49 passed, 1 warning in 45.13s`** (exit `0`).
- **Frontend:** `npm run typecheck` exit `0`, `npm run lint` → `No ESLint warnings or errors` (exit `0`), `npm run test` → **`7 passed (7)` files, `17 passed (17)` tests**, `npm run build` → **`Generating static pages (32/32)`**, exit `0`.

### 3. Remaining Live-Infrastructure Limitations
- PostgreSQL `SELECT ... FOR UPDATE` row-locking behavior (both capacity and file versioning) has **not** been tested against a live PostgreSQL server (SQLite used locally).
- ClamAV (`clamd`) and AWS S3 storage remain unverified locally.
- No Git commit or push was executed.


---

## Phase 8 (Revised) — Manual Payments + Indore-Only Operations + Location-Based Writer Discovery

**Status:** Complete (uncommitted locally; pending review before commit/push)

### 1. Summary
Replaced the cancelled Razorpay draft cleanly with:
- **Part A — Manual Payment Management:** Admin-configurable UPI / bank transfer / cash instructions (`manual_payment_settings`), client submission + optional private receipt proof upload (`payments`, `payment_status_history`), strict forward-only transitions (`PENDING` → `SUBMITTED` → `UNDER_REVIEW` → `SUCCEEDED` / `REJECTED` / `FAILED` / `CANCELLED`), admin approve/reject with mandatory reason, zero auto-approval, zero fake bank details, and `PAYMENT_REQUIRE_BEFORE_WORK=true` execution gate.
- **Part B — Indore-Only Service Operations:** Configurable `service_areas` table auto-seeding Indore, Madhya Pradesh, India (`pin_prefix="452"`), backend address/PIN validation (`POST /api/v1/service-areas/validate`), admin management UI (`/admin/service-areas`), and audited exceptions (`location_audit_events`).
- **Part C — Location-Based Writer Discovery:** Opt-in browser geolocation (`NearbyWriterPanel`) with manual area/PIN fallback, transient client coordinates (never persisted), vendor service location fields (`service_city`, `service_areas`, `service_pin_codes`, `service_latitude`, `service_longitude`, `accepts_in_person`, `accepts_remote` — exact home addresses and raw coords never exposed publicly), Haversine distance with `5 → 10 → 15 km` radius expansion strictly inside active Indore, and capacity-first ranking (`verified+0 → verified+1 → verified+2 → full → unavailable`, nearest first).

### 2. Migration
- `backend/alembic/versions/0008_phase8_manual_pay_location.py` (`revision = "0008_phase8_manual_pay_loc"`, `down_revision = "0007_phase7_file_version_uq"`), fully reversible via `downgrade()`.

### 3. Exact Test & Build Results
- **Backend (`backend/`):**
  - `python -m compileall -q app alembic` → exit `0`
  - `ruff check app tests alembic` → `All checks passed!` (exit `0`)
  - `pytest -q` → **`51 passed, 1 warning in 50.39s`** (exit `0`) — includes full Phase 1–7 regressions plus `tests/test_phase8_manual_payments_and_location.py`.
- **Frontend (`frontend/`):**
  - `npm run typecheck` (`tsc --noEmit`) → exit `0`
  - `npm run lint` (`next lint`) → `No ESLint warnings or errors` (exit `0`)
  - `npm run test` (`vitest run`) → **`8 passed (8)` files, `19 passed (19)` tests** (exit `0`)
  - `npm run build` (`next build`) → **`Generating static pages (35/35)`**, exit `0`.

### 4. Known Limitations & Remaining Findings
- **Live PostgreSQL unverified locally:** Row locks (`SELECT ... FOR UPDATE` on `orders` and `payments`) were not executed against live PostgreSQL (SQLite used locally).
- **Medium (Scaling):** `discover_nearby_writers` ranks eligible writers inside active Indore in Python memory after a single grouped count query; add PostGIS or bounding-box SQL pre-filtering if expanding across multiple metro cities.
- **Low (Browser QA):** Live browser geolocation prompt & mobile viewport checks remain manual.
- **Explicitly out of scope:** No Razorpay/online gateways, refunds, vendor payouts, withdrawals, accounting ledger, or Notes Marketplace.
- No Git commit or push was executed.


---

## Phase 8 (Revised) — Final Remediation and Security Verification

**Status:** Complete (uncommitted locally; pending review before commit/push)

### 1. Corrections Applied
1. **Method-specific payment settings validation** (`backend/app/services/manual_payments.py`, `backend/app/api/v1/endpoints/manual_payments.py`):
   - `UPI` requires valid `upi_id` regex match or `upi_qr_url`; `BANK_TRANSFER` requires all 4 bank fields; `CASH` requires explicit `instructions` (min 10 chars).
   - Incomplete enabled methods fail with `422 Unprocessable Content` and are never exposed to clients or accepted on submission.
2. **Real persisted per-order service-area exception** (`backend/app/models/order.py`, `backend/alembic/versions/0009_phase8_area_exception.py`, `backend/app/services/location.py`, `backend/app/api/v1/endpoints/locations.py`):
   - Persists `service_area_exception_approved`, `_by_user_id`, `_at`, and `_reason` on `orders` alongside immutable `location_audit_events`.
   - `validate_service_location(..., order=...)` honors approved exceptions strictly for that specific `order_id`; all other orders remain Indore-restricted.
3. **GPS & Indore boundary enforcement** (`backend/app/services/location.py`, `backend/app/api/v1/endpoints/locations.py`):
   - Added `is_within_active_service_area_boundary(...)` checking `(lat, lng)` against active `ServiceArea` center/radius. Out-of-boundary coordinates return `within_service_area: false`, `items: []`, `total: 0`.
   - Radius expansion (`5 → 10 → 15 km`) is capped by the matched active service area's `radius_km`.
4. **Tests added** (`backend/tests/test_phase8_manual_payments_and_location.py`):
   - `test_payment_method_validation_real_area_exception_and_gps_boundary` verifying method validation (`422`), persisted per-order exception eligibility vs global restriction, non-admin block (`403`), out-of-boundary GPS (`within_service_area=False`, `items=[]`), invalid `lat=999` (`422`), non-admin approve block (`403`), and no downgrade after `SUCCEEDED` (`409`).

### 2. Exact Verification Results
- **Backend:** `compileall` exit `0`, `ruff check app tests alembic` → `All checks passed!` (exit `0`), `pytest -q` → **`52 passed, 1 warning in 31.29s`** (exit `0`).
- **Frontend:** `npm run typecheck` exit `0`, `npm run lint` → `No ESLint warnings or errors` (exit `0`), `npm run test` → **`8 passed (8)` files, `19 passed (19)` tests**, `npm run build` → **`Generating static pages (35/35)`**, exit `0`.

### 3. Remaining Limitations (Not Verified Locally)
- Live PostgreSQL `SELECT ... FOR UPDATE` multi-connection concurrency (for manual payment approvals, order creation, capacity, and file versioning) has **not** been tested locally (SQLite used).
- Live ClamAV scanning, AWS S3 storage, and interactive browser geolocation QA remain manual deployment checks.
- No Git commit or push was executed.


---

## Phase 8 Integration Correction: Quotation Service Location → Order

**Status:** Complete (uncommitted locally; pending review before commit/push)

### 1. Root Cause Fixed
Previously, the quotation-to-order workflow did not collect, validate, persist, or copy the client's service location onto `QuotationRequest` or the created `Order`.

### 2. Implementation Summary
- **Migration `0010_phase8_quotation_service_location`** (revises `0009_phase8_area_exception`, reversible): added nullable `service_address`, `service_area_id` (FK `service_areas.id`), `service_city`, `service_state`, `service_pin_code`, `service_landmark`, `service_latitude`, `service_longitude` on `quotation_requests`, plus `service_area_id` on `orders`.
- **Backend validation & transfer:**
  - `QuotationRequestCreate` (`backend/app/schemas/pricing.py`) requires address, city, state, 6-digit PIN, optional landmark, and optional paired lat/lng (`@model_validator`).
  - `create_quotation_request()` validates via `validate_service_location()` (`422` if ineligible) and stores the server-matched `service_area_id` snapshot.
  - `accept_quote()` revalidates the saved location against currently active service areas **before** mutating quotation state (no exception bypass for uncreated orders).
  - `create_order_from_accepted_quotation()` copies all 8 location fields atomically onto `Order` and includes address details in `requirements_snapshot`.
- **Frontend:**
  - Added typed `QuotationRequestCreatePayload` (`frontend/src/lib/api/pricing.ts`).
  - Added **Service Location** section with Indore/MP defaults (no fabricated street address) and optional explicit GPS button in `frontend/src/app/client/quotations/new/page.tsx`.
  - Displayed saved service location in `frontend/src/app/client/quotations/[request_id]/page.tsx`.

### 3. Exact Verification Results
- **Backend:** `compileall` exit `0`, `ruff check app tests alembic` → `All checks passed!` (exit `0`), full `pytest` suite → 52 passed + 1 updated fixture (`test_expired_quotation_cannot_be_accepted`) re-run → `3 passed` (53/53 green).
- **Frontend:** `npm run typecheck` exit `0`, `npm run lint` → `No ESLint warnings or errors` (exit `0`), `npm run test` → **`8 passed (8)` files, `19 passed (19)` tests**, `npm run build` → **`Generating static pages (35/35)`**, exit `0`.

### 4. Remaining Limitations
- Live PostgreSQL migration/row-lock concurrency, ClamAV scanning, AWS S3 storage, and interactive browser GPS testing remain unverified locally.
- No Git commit or push was executed.


---

## Phase 8 — Final Comprehensive Audit & Remediation

**Status:** Approved for commit (production deployment pending live PostgreSQL, S3, ClamAV, and browser GPS verification)

### 1. Confirmed Findings Fixed During Final Audit
1. **MEDIUM — Unauthenticated order-exception oracle on `POST /api/v1/service-areas/validate`** (`backend/app/api/v1/endpoints/locations.py`, `validate_service_address`):
   - **Problem:** When `payload.order_id` was supplied, the public endpoint looked up the order without authenticating the caller, allowing outsiders to infer `exception_applied: true`.
   - **Fix:** When `payload.order_id` is provided, now calls `get_current_auth_context` and requires `ADMIN`, owning `CLIENT`, or assigned `VENDOR`; returns `401` if unauthenticated and `404` if unauthorized.
2. **LOW — Single-sided coordinate pair silently ignored on `GET /api/v1/writers/nearby`** (`backend/app/api/v1/endpoints/locations.py`, `discover_nearby_writers`):
   - **Problem:** Passing only `lat` or only `lng` skipped distance filtering silently.
   - **Fix:** Rejects mismatched coordinate pairs with `422 Unprocessable Content`.

### 2. Tests Added
- Added assertions in `backend/tests/test_phase8_manual_payments_and_location.py` for:
  - `401` unauthenticated `order_id` exception probe on `POST /api/v1/service-areas/validate`
  - `404` cross-user `order_id` exception probe
  - `422` single-sided `GET /api/v1/writers/nearby?lat=22.7196`

### 3. Exact Final Verification Results
- **Alembic:** `alembic heads` → **`0010_phase8_quotation_service_location (head)`** (single linear head: `0001`→`0002`→`0003`→`0004`→`0005`→`0006`→`0007`→`0008`→`0009`→`0010`).
- **Backend:**
  - `python -m compileall -q app tests` → exit `0`
  - `python -m ruff check .` → `All checks passed!` (exit `0`)
  - `python -m pytest -q` → **`53 passed, 1 warning in 90.81s`** (exit `0`)
- **Frontend:**
  - `npm run typecheck` → exit `0`
  - `npm run lint` → `No ESLint warnings or errors` (exit `0`)
  - `npm run test` → **`8 passed (8)` files, `19 passed (19)` tests** (exit `0`)
  - `npm run build` → **`Generating static pages (35/35)`**, exit `0`
- **Static security scan:** Zero Razorpay references in executable code (only comments), zero hardcoded bank/UPI details, zero `localStorage`/`sessionStorage`/`dangerouslySetInnerHTML`.

### 4. Remaining Infrastructure-Dependent Checks (Not Executed Locally)
- Live PostgreSQL migration execution (`alembic upgrade head` covering `0008`–`0010`) and multi-connection `SELECT ... FOR UPDATE` row-locking concurrency tests.
- AWS S3 storage backend wiring (`STORAGE_BACKEND=s3` currently returns `503`).
- ClamAV (`clamd`) malware scanner daemon integration (`MALWARE_SCAN_ENABLED=false`).
- Interactive browser geolocation prompt, dark/light theme, and mobile viewport QA.
- Distributed rate limiter (Redis / AWS WAF) for multi-task ECS Fargate deployments.

### 5. Recommendation
**Phase 8 approved for commit.** Production deployment remains blocked pending the live infrastructure checks above. No `git add`, `git commit`, or `git push` was executed.


---

## Phase 9 — Accounting, Vendor Payouts & Manual Refunds

### Summary
Implemented immutable double-entry accounting, configurable 10% commission snapshot recognition, manual writer payouts, full/partial manual client refunds, strict RBAC/CSRF protection, and dedicated Admin & Vendor dashboards — reusing the existing Phase 5/6/8 manual payment and order lifecycle with **no Razorpay, Stripe, online gateways, or automated bank transfers**.

### Migration
- **`backend/alembic/versions/0011_phase9_accounting_payouts.py`** (single head `0011_phase9_accounting_payouts`, revising `0010_phase8_quotation_service_location`):
  - `ledger_accounts`, `journal_entries`, `ledger_lines`
  - `vendor_payout_accounts`, `vendor_payouts`
  - `manual_refunds`, `financial_audit_events`
  - All monetary columns use `Numeric(12, 2)` / `Decimal` with `CHECK (amount > 0)` constraints and unique `idempotency_key` / `transaction_reference` indexes.

### Key Files Created / Modified
- **Backend (new):**
  - `backend/app/models/accounting.py`
  - `backend/alembic/versions/0011_phase9_accounting_payouts.py`
  - `backend/app/services/accounting.py`
  - `backend/app/schemas/accounting.py`
  - `backend/app/api/v1/endpoints/accounting.py`
  - `backend/tests/test_phase9_accounting_and_payouts.py`
- **Backend (modified):**
  - `backend/app/models/__init__.py`
  - `backend/app/api/v1/router.py`
  - `backend/app/api/v1/endpoints/manual_payments.py` (atomic `post_payment_verified_entry` hook)
  - `backend/app/services/orders.py` (atomic `post_order_completed_entry` hook on `COMPLETED`)
- **Frontend (new):**
  - `frontend/src/lib/api/accounting.ts`
  - `frontend/src/lib/api/accounting.test.ts`
  - `frontend/src/app/admin/finance/page.tsx`
  - `frontend/src/app/vendor/earnings/page.tsx`
- **Frontend (modified):**
  - `frontend/src/components/profiles/profile-shell.tsx` (added `Finance` and `Earnings` nav links)
- **Documentation:**
  - `docs/ACCOUNTING_ARCHITECTURE.md` (new)
  - `docs/API_DOCUMENTATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `PROJECT_REVIEW.md`

### Exact Verification Results
- **Alembic:** `alembic heads` → `0011_phase9_accounting_payouts (head)` (single linear head)
- **Backend Compile:** `python -m compileall -q app tests` → exit 0
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`55 passed, 1 warning in 81.79s`** (warning: `StarletteDeprecationWarning` for `httpx` with `starlette.testclient`)
- **Frontend Typecheck:** `npm run typecheck` (`tsc --noEmit`) → exit 0
- **Frontend Lint:** `npm run lint` (`next lint`) → `No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` (`vitest run`) → **`9 passed (9)` test files / `21 passed (21)` tests**
- **Frontend Build:** `npm run build` (`next build`) → **`37/37` static pages generated**, exit 0

### Remaining Risks & Manual Verification
- Automated backend tests run against in-memory SQLite where PostgreSQL `SELECT ... FOR UPDATE` is a no-op; live PostgreSQL migration execution (`alembic upgrade head` / `downgrade`) and concurrent payout/refund row-locking must be verified in staging before production deployment.
- No Git commit or push was performed. Phase 10 has not been started.


---

## Phase 9 Remediation — Writer Receivable Recovery & Client Refund Destination Verification

### Summary
Remediated both confirmed Phase 9 financial gaps without modifying migrations `0001`–`0011`, rewriting the accounting system, committing/pushing to Git, or starting Phase 10:
1. **Explicit Writer Refund Recovery (`WRITER_RECEIVABLE:{vendor_profile_id}`):**
   - `post_refund_paid_entry()` now offsets `WRITER_PAYABLE` **only up to its available positive balance** (`payable_offset = min(writer_rev, payable_bal)`), ensuring `WRITER_PAYABLE` never goes negative, and books any already-paid excess as `DR WRITER_RECEIVABLE:{vendor_id}` (`ASSET`).
   - `post_order_completed_entry()` calls `recover_writer_receivable()`, posting a separate balanced, immutable `WRITER_RECEIVABLE_RECOVERY` journal entry (`DR WRITER_PAYABLE / CR WRITER_RECEIVABLE`) with unique `idempotency_key=f"receivable_recovery:{order_id}"`.
   - Exposed `outstanding_recoverable_balance`, `recovered_from_future_earnings`, and `recovery_history` on `GET /api/v1/vendor/earnings` and `/vendor/earnings`, and `writer_receivable_balance`, `writer_receivables`, and `recovery_history` on `GET /api/v1/admin/finance/summary` and `/admin/finance`.
2. **Client Refund Destination Verification (`0012_phase9_recovery_refund_dest`):**
   - Added 11 reversible columns to `manual_refunds` via `backend/alembic/versions/0012_phase9_recovery_refund_dest.py`.
   - Client refund requests require `destination_ownership_confirmed=true` and matching destination details (`ORIGINAL_SOURCE`, `UPI`, or `BANK_TRANSFER`).
   - Added `POST /api/v1/admin/finance/refunds/{refund_id}/verify-destination` (`ADMIN` + CSRF).
   - Enforced sequential gates (`409` on violation): `verify-destination` → `approve` → `mark-paid` (unique UTR required).
   - Masked sensitive values (`destination_upi_masked`, `destination_account_number_masked`, `destination_ifsc_masked`) in API responses and UI; raw destination values are never logged in audit events.

### Exact Verification Results
- **Alembic:** `alembic heads` → `0012_phase9_recovery_refund_dest (head)` (single linear head). Note: full from-scratch `alembic upgrade head` on SQLite is blocked by an earlier immutable migration using `ALTER` constraint syntax (requires PostgreSQL in staging; `0012` itself uses `batch_alter_table`).
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`58 passed, 1 warning in 99.12s`** (`5` tests in `test_phase9_accounting_and_payouts.py`, `53` regression tests across Phases 1–8)
- **Frontend Typecheck:** `npm run typecheck` (`tsc --noEmit`) → exit `0`
- **Frontend Lint:** `npm run lint` (`next lint`) → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` (`vitest run`) → **`9 passed (9)` files / `21 passed (21)` tests**
- **Frontend Build:** `npm run build` (`next build`) → **`37/37` static pages generated**, exit `0`
- **Git Status:** No `git add`, `git commit`, or `git push` performed. Phase 10 not started.


---

## Phase 10 — Notifications, Portal Completion & Operational UI

### Summary
Completed Phase 10A–10G without modifying migrations `0001`–`0012`, introducing WebSockets/Redis/S3/ClamAV/Terraform/ratings, performing any Git operations, or starting Phase 11:
- **10A (Notification System):** Reversible migration `0013_phase10_notifications` adding `notifications` table (`dedupe_key` unique, ownership & composite indexes), transaction-safe `create_notification()` / `notify_admins()`, best-effort synchronous `send_notification_email_safe()`, and 4 authenticated REST endpoints (`/notifications`, `/unread-count`, `/{id}/read`, `/read-all`) with CSRF and `404` cross-user isolation. Wired event hooks across quotations, orders, manual payments, accounting (payouts/refunds), chat (excluding sender and message body), and vendor verifications.
- **10B (Notification Bell):** Replaced static bell in `DashboardLayout` with live `NotificationBell` (unread badge, popover, mark-read, mark-all-read, navigation, loading/empty/error states).
- **10C (Real Portal Dashboards):** Replaced all 3 Phase 1 `DashboardPlaceholder` pages (`/client`, `/vendor`, `/admin`) with live data-backed overviews preserving Phase 9 writer recovery transparency.
- **10D (Admin Vendor Verification UI):** Created `/admin/verifications` wired to `/api/v1/admin/vendor-verifications` with status filtering, detail review, confirmation dialogs, and review notes; added nav entry in `profile-shell.tsx`.
- **10E (Client Refund UI):** Created `ClientOrderRefundSection` mounted in `/client/orders/[order_id]` supporting `ORIGINAL_SOURCE`, `UPI`, `BANK_TRANSFER`, mandatory ownership confirmation, masked destination history, and sequential status display.
- **10F (Admin Finance Writer Selector):** Added `GET /api/v1/admin/finance/writer-balances` (`ADMIN` only, omits private payout account details) and replaced manual UUID input on `/admin/finance` with a searchable writer balance selector.
- **10G (Targeted Hygiene):** Added rate limits to `upsert_vendor_payout_account` (`10/300s`), `request_client_refund` (`10/300s`), and `record_admin_payout` (`20/60s`). Updated stale FastAPI OpenAPI description (`main.py`) and `app_version` (`1.0.0`).

### Exact Verification Results
- **Alembic:** `alembic heads` → `0013_phase10_notifications (head)` (single linear head)
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`61 passed, 1 warning in 126.08s`** (`3` new Phase 10 tests + `58` Phase 1–9 tests; warning: `StarletteDeprecationWarning` for `httpx` with `starlette.testclient`)
- **Frontend Typecheck:** `npm run typecheck` (`tsc --noEmit`) → exit `0`
- **Frontend Lint:** `npm run lint` (`next lint`) → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` (`vitest run`) → **`10 passed (10)` files / `23 passed (23)` tests**
- **Frontend Build:** `npm run build` (`next build`) → **`38/38` static pages generated**, exit `0`

### Remaining Limitations & Staging Requirements
- Automated backend tests use in-memory SQLite; live PostgreSQL migration execution (`0001`→`0013`) and concurrent row locking must be validated in staging before production rollout.
- Notification email delivery is synchronous best-effort (no background queue/outbox in Phase 10).
- Frontend tests cover API client wrappers and OAuth guard only; browser E2E/component tests remain a future improvement.
- No `git add`, `git commit`, `git reset`, `git checkout`, or `git push` was run. Phase 11 has not been started.


---

## Phase 10 Targeted Remediation — Post-Commit Emails, Submission Deduplication & Tests

### Exact Changes
- **Post-Commit Order Emails (`backend/app/services/orders.py`, `backend/app/api/v1/endpoints/orders.py`, `backend/app/api/v1/endpoints/admin_orders.py`):**
  - Removed both `send_notification_email_safe()` calls from inside `transition_order_status()`.
  - Added `send_order_transition_email_after_commit()` and invoked it strictly **after `db.commit()`** at all 4 endpoint call sites capable of transitioning to `SUBMITTED` or `COMPLETED`.
  - In-app notifications remain inside the caller's DB transaction and roll back atomically if the transaction fails.
- **Repeated Submission Deduplication (`backend/app/services/orders.py`):**
  - Flushed the new `OrderStatusHistory` row inside `transition_order_status()` to populate `history.id`.
  - Switched order notification `dedupe_key` to `order:{order.id}:history:{history.id}:{recipient}` (and `dedupe_prefix` for admin dispute alerts), so every genuine revision-resubmission creates a distinct notification while retries of the same transition remain deduplicated.
- **New Automated Tests (`backend/tests/test_phase10_notifications_and_ops.py`):**
  - `test_chat_notification_excludes_sender_and_hides_message_body`
  - `test_refund_and_admin_payout_rate_limits` (`429` on both refund and admin payout endpoints)
  - `test_repeated_submission_dedupe_and_post_commit_email_safety` (verifies zero email before commit, rollback leaves zero notifications, SMTP failure after commit does not roll back `SUBMITTED`, and repeated `SUBMITTED` cycles emit distinct notifications)

### Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`64 passed, 1 warning in 138.82s`** (`6` Phase 10 tests + `58` Phase 1–9 tests)
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` → **`10 passed (10)` files / `23 passed (23)` tests**
- **Frontend Build:** `npm run build` → **`38/38` static pages generated**, exit `0`
- **Migrations:** `0001`–`0013` untouched (`git diff --name-only backend/alembic/versions/` is empty).
- **Git:** No mutating Git commands, commits, or pushes performed. Phase 11 not started.
- **Staging Requirement:** Live PostgreSQL migration (`0001`→`0013`) and concurrent row-locking validation remain required in staging before production rollout.


---

## Phase 10 Final Remediation — Dashboard Partial Error States & Finance Selector Isolation

### Exact Files Changed
- `frontend/src/app/client/page.tsx`
- `frontend/src/app/vendor/page.tsx`
- `frontend/src/app/admin/page.tsx`
- `frontend/src/app/admin/finance/page.tsx`
- `PROJECT_REVIEW.md`

### Implementation Details
- **Client, Vendor & Admin Dashboards:** Replaced silent `.catch(() => [])` / `.catch(() => null)` / zero-value fallbacks with `Promise.allSettled([...])`. Each failed widget records an error message displayed in a visible `role="alert"` banner; failed KPI cards render `"—"` instead of `0`, failed list cards render their error message instead of empty-state text, and the admin ledger reconciliation badge renders `"Unavailable"` when finance summary loading fails. Successfully loaded widgets always remain visible.
- **Admin Finance Writer-Balance Selector Isolation:** Caught `fetchAdminWriterBalances()` errors independently from summary/payouts/refunds/ledger/auditEvents inside `loadAll()`. On failure, an inline `role="alert"` warning is shown inside the payout card and the selector is disabled while all other finance sections remain fully usable.

### Verification Results
- **Frontend Typecheck:** `npm run typecheck` (`tsc --noEmit`) → exit `0`
- **Frontend Lint:** `npm run lint` (`next lint`) → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` (`vitest run`) → **`10 passed (10)` files / `23 passed (23)` tests**
- **Frontend Build:** `npm run build` (`next build`) → **`38/38` static pages generated**, exit `0`

### Remaining Limitations
- No React Testing Library / Playwright component tests exist yet to directly simulate partial API failures in the browser (Vitest covers API client wrappers and OAuth guard only).
- No database migrations were modified. No Git mutations were performed. Phase 11 has not been started.


---

## Phase 10 Refund Flow Final Remediation

### Root Causes
1. `request_client_refund()` read the target `ManualPayment` with `db.get()` without PostgreSQL row-level locking (`SELECT ... FOR UPDATE`), leaving a race window where concurrent requests against the same payment could read the same cumulative prior refund total and exceed `payment.amount`.
2. `ClientOrderRefundSection` silently converted payment and refund-history API errors into empty arrays via `.catch(() => [])`, auto-picked only the first `SUCCEEDED` payment when multiple existed, did not compute/enforce remaining refundable balance per payment, and lacked a synchronous duplicate-submit ref guard.

### Exact Files Created / Modified
- **Modified:**
  - `backend/app/api/v1/endpoints/accounting.py` (added `_lock_payment_for_refund()` using `with_for_update()` on PostgreSQL inside `request_client_refund()`)
  - `backend/tests/test_phase10_notifications_and_ops.py` (added `test_refund_cumulative_balance_rejected_exclusion_and_multi_payment_isolation`)
  - `frontend/src/components/orders/client-order-refund-section.tsx` (added `computeRemainingRefundable()`, multi-payment selector, `Promise.allSettled` partial-error states with Retry buttons, JS validation with `noValidate`, `useRef` duplicate-submission guard, clean UTF-8 em dashes)
  - `PROJECT_REVIEW.md`
- **Created:**
  - `frontend/src/components/orders/client-order-refund-section.test.ts`

### Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`65 passed, 1 warning in 120.01s`** (`7` Phase 10 tests + `58` Phase 1–9 tests)
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` → **`11 passed (11)` files / `25 passed (25)` tests**
- **Frontend Build:** `npm run build` → **`38/38` static pages generated**, exit `0`

### PostgreSQL & Production Limitations
- No API contract breaking changes.
- Automated tests run on in-memory SQLite (where `SELECT ... FOR UPDATE` is a no-op). The PostgreSQL dialect compilation test asserts `FOR UPDATE` SQL generation, but **live PostgreSQL migration (`0001`→`0013`) and concurrent two-session refund/payout/recovery tests remain mandatory in staging before production deployment**.
- No Git mutations were performed. Phase 11 has not been started.


---

## Phase 11 — Production Hardening & Infrastructure

### Summary
Implemented all six Phase 11 production-hardening infrastructure areas (adapters, safeguards, IaC, runbooks, and tests) without modifying migrations `0001`–`0013`, performing any Git mutations, provisioning live AWS resources, or starting Phase 12.

### Key Files Created / Modified
- **Backend Modified:** `backend/requirements.txt` (`boto3`, `redis`), `backend/.env.example`, `backend/app/core/config.py`, `backend/app/core/rate_limit.py`, `backend/app/main.py`, `backend/app/services/storage.py`, `backend/app/services/malware_scanner.py`, `backend/app/api/v1/endpoints/chat.py`
- **Backend Tests Created:** `backend/tests/test_phase11_infrastructure.py`, `backend/tests/test_phase11_postgres_integration.py` (gated by `TEST_POSTGRES_URL`)
- **Terraform IaC Created (`infrastructure/terraform/`):** `versions.tf`, `variables.tf`, `networking.tf`, `s3_kms.tf`, `rds_redis.tf`, `ecs_iam.tf`, `outputs.tf`, `terraform.tfvars.example` (frontend remains separate in `infrastructure/amplify.yml`)
- **Documentation Created / Updated:** `docs/PHASE_11_PRODUCTION_HARDENING.md`, `docs/DEPLOYMENT_ARCHITECTURE.md`, `docs/DISASTER_RECOVERY.md`, `docs/SECURITY.md`, `PROJECT_REVIEW.md`

### Exact Verification Results
- **Alembic:** `alembic heads` → `0013_phase10_notifications (head)` (single linear head)
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`69 passed, 2 skipped, 1 warning in 314.48s`** (the 2 skipped are `test_phase11_postgres_integration.py`, honestly skipped because `TEST_POSTGRES_URL` is not configured)
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` → **`11 passed (11)` files / `25 passed (25)` tests**
- **Frontend Build:** `npm run build` → **`38/38` static pages generated**, exit `0`
- **Terraform static secret scan:** zero hardcoded credentials (`manage_master_user_password = true` only)

### Externally Blocked Items (Not Available Locally)
- `docker`, `psql`, `terraform`, `redis-server`, and `clamd` are **not installed** in the local Windows environment.
- Live PostgreSQL migration/concurrency execution, live S3 upload/download verification, live Redis rate-limit verification, live ClamAV scan verification, `terraform fmt`/`validate`, and RDS restore drill remain **BLOCKED** pending staging AWS/container infrastructure.
- No Git operations performed. Phase 12 has not been started.


---

## Phase 11 Security Correction — Centralized Malware Scanning for All Uploads

### Root Cause
ClamAV scanning was previously invoked only in `backend/app/api/v1/endpoints/chat.py`. The remaining four upload endpoints (`client_profile.py`, `vendor_profile.py`, `media.py`, `manual_payments.py`) persisted validated bytes directly via `storage.save()` without scanning. In addition, `ClamAVSocketScanner.scan()` performed a single `recv(4096)` read instead of reading until the protocol terminator.

### Changes Implemented
- **Centralized Policy (`backend/app/services/malware_scanner.py`):**
  - Added shared `scan_upload_or_reject()` returning `ScanResult` on `CLEAN` (or `PENDING_SCAN` in non-production with `MALWARE_SCAN_ENABLED=false`), raising HTTP `422` on `INFECTED`, and raising HTTP `503` on `SCAN_FAILED`, unexpected exceptions, or `PENDING_SCAN` in production / when scanning is enabled.
  - Hardened `ClamAVSocketScanner._read_full_response()` to read fragmented TCP chunks up to `64 KB` until NUL/newline terminator with a bounded timeout; incomplete, empty, or malformed responses always return `SCAN_FAILED`.
- **Wired Into All 5 Upload Endpoints (after validation, before `storage.save()`):**
  - `backend/app/api/v1/endpoints/chat.py` (also records `FILE_UPLOAD_BLOCKED_INFECTED` audit event on `422`)
  - `backend/app/api/v1/endpoints/client_profile.py`
  - `backend/app/api/v1/endpoints/vendor_profile.py`
  - `backend/app/api/v1/endpoints/media.py`
  - `backend/app/api/v1/endpoints/manual_payments.py`
- **Tests (`backend/tests/test_phase11_infrastructure.py`):**
  - `test_clamav_fragmented_malformed_and_interrupted_responses`
  - `test_scan_upload_or_reject_policy_all_outcomes`
  - `test_media_upload_blocks_infected_and_scan_failed_without_saving`
- **Documentation:** Updated `docs/PHASE_11_PRODUCTION_HARDENING.md`, `docs/SECURITY.md`, and `PROJECT_REVIEW.md`.

### Exact Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!` (after fixing 3 import-sort items)
- **Backend Tests:**
  - Full suite run: `pytest -q` → `71 passed, 2 skipped, 1 failed` (`test_media_upload_blocks_infected_and_scan_failed_without_saving` failed due to wrong enum literal `PORTFOLIO_ATTACHMENT` instead of `PORTFOLIO`)
  - After fixing enum literal to `PORTFOLIO`: `pytest tests/test_phase11_infrastructure.py -v` → **`7 passed, 1 warning in 1.54s`**
  - The `2 skipped` tests are `test_phase11_postgres_integration.py` (`TEST_POSTGRES_URL` not set locally).
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` → **`11 passed (11)` files / `25 passed (25)` tests**
- **Frontend Build:** `npm run build` → **`38/38` static pages generated**, exit `0`

### Boundaries Confirmed
- No database migrations modified. No AWS resources provisioned. No Git operations performed. Phase 12 not started.


---

## Phase 12 — Admin Control Center & Platform Operations

### Summary
Implemented the unified Admin Control Center as one phase, reusing all existing Phase 1–11 admin workflows (`admin_verifications`, `admin_orders`, `admin_pricing`, `manual_payments`, `accounting`, `locations`, `portals`) and closing the confirmed gaps in user management, client directory, vendor reinstatement, overview metrics, content moderation, announcements, non-secret settings, and immutable audit logs.

### Migration
- **`backend/alembic/versions/0014_phase12_admin_ops.py`** (single linear head `0014_phase12_admin_ops`, revising `0013_phase10_notifications`):
  - `admin_audit_events` (append-only)
  - `moderation_reports`
  - `platform_announcements`
  - `platform_settings`

### Key Files Created / Modified
- **Backend created:** `backend/app/models/admin_ops.py`, `backend/app/schemas/admin_ops.py`, `backend/app/api/v1/endpoints/admin_ops.py`, `backend/alembic/versions/0014_phase12_admin_ops.py`, `backend/tests/test_phase12_admin_ops.py`
- **Backend modified:** `backend/app/models/__init__.py`, `backend/app/api/v1/router.py`, `backend/app/api/v1/endpoints/admin_verifications.py` (added `/reinstate`)
- **Frontend created:** `frontend/src/lib/api/admin-ops.ts`, `frontend/src/lib/api/admin-ops.test.ts`, `frontend/src/app/admin/users/page.tsx`, `frontend/src/app/admin/moderation/page.tsx`, `frontend/src/app/admin/settings/page.tsx`, `frontend/src/app/admin/audit-logs/page.tsx`
- **Frontend modified:** `frontend/src/app/admin/page.tsx`, `frontend/src/components/profiles/profile-shell.tsx`
- **Documentation:** `docs/API_DOCUMENTATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `PROJECT_REVIEW.md`

### Exact Verification Results
- **Alembic:** `alembic heads` → `0014_phase12_admin_ops (head)`
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`73 passed, 2 skipped, 1 warning in 161.35s`** (the 2 skipped are `test_phase11_postgres_integration.py` awaiting `TEST_POSTGRES_URL`)
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` → **`12 passed (12)` files / `26 passed (26)` tests**
- **Frontend Build:** `npm run build` → **`42/42` static pages generated**, exit `0`

### Known Limitations & Boundaries
- Post-order review moderation is **not active** because a Reviews & Ratings module does not exist yet in Phases 1–12.
- Live PostgreSQL migration (`0001`→`0014`), Redis, S3, ClamAV, and `terraform validate` remain externally blocked until staging infrastructure is available.
- No Git operations were performed. No AWS infrastructure was provisioned. Phase 13 has not been started.


---

## Phase 12 Targeted Security Corrections

### Exact Files Changed
- `backend/app/api/deps.py` (added `get_optional_auth_context`)
- `backend/app/models/admin_ops.py` (added ORM `before_update`/`before_delete` append-only listeners on `AdminAuditEvent`)
- `backend/app/schemas/admin_ops.py` (strict `Literal` for `action_taken` and secret-like key rejection validator on `PlatformSettingUpdateRequest.value_json`)
- `backend/app/api/v1/endpoints/admin_ops.py` (audience filtering on `GET /announcements`; last-admin `FOR UPDATE` protection on `PATCH /admin/users/{user_id}/status`)
- `backend/tests/test_phase12_admin_ops.py` (added `test_announcement_audience_isolation_and_inactive_exclusion` and `test_last_admin_protection_audit_immutability_and_strict_validation`)
- `docs/SECURITY.md`, `PROJECT_REVIEW.md`

### Exact Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`75 passed, 2 skipped, 1 warning in 110.56s`** (`2` skipped: `test_phase11_postgres_integration.py` awaiting `TEST_POSTGRES_URL`)
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` → **`12 passed (12)` files / `26 passed (26)` tests**
- **Frontend Build:** `npm run build` → **`42/42` static pages generated**, exit `0`

### Remaining Limitations
- `AdminAuditEvent` immutability is enforced at the API + SQLAlchemy ORM layer (not cryptographic or DB-superuser-proof).
- Concurrent two-session PostgreSQL testing of last-admin `SELECT ... FOR UPDATE` locking remains required in staging.
- No Git operations performed. No AWS resources provisioned. Phase 13 has not been started.


---

## Phase 13 — Analytics, Reporting & Language-Based Writer Matching

### Summary
Implemented Phase 13 as one unified phase: role-based analytics (Admin, Client, Vendor) distinguishing Gross Transaction Value (GTV) from actual Platform Commission Revenue, pure-stdlib CSV/XLSX/PDF report exports, and backend-enforced Hindi/English (`HINDI`, `ENGLISH`) writer matching reusing the existing `vendor_languages` table.

### Migration
- **`backend/alembic/versions/0015_phase13_writing_language.py`** (single linear head `0015_phase13_writing_language`, revising `0014_phase12_admin_ops`):
  - Adds nullable indexed `writing_language` (`String(24)`) to `quotation_requests` and `orders`.
  - Historical records are intentionally left `NULL` (displayed as `UNSPECIFIED` in analytics) rather than arbitrarily backfilled.

### Key Files Created / Modified
- **Backend created:** `backend/app/services/language_matching.py`, `backend/app/services/analytics.py`, `backend/app/services/report_export.py`, `backend/app/api/v1/endpoints/analytics.py`, `backend/alembic/versions/0015_phase13_writing_language.py`, `backend/tests/test_phase13_analytics_and_language.py`
- **Backend modified:** `backend/app/models/pricing.py`, `backend/app/models/order.py`, `backend/app/schemas/pricing.py`, `backend/app/services/pricing.py`, `backend/app/services/orders.py`, `backend/app/api/v1/endpoints/quotations.py`, `backend/app/api/v1/router.py`
- **Frontend created:** `frontend/src/lib/api/analytics.ts`, `frontend/src/lib/api/analytics.test.ts`, `frontend/src/components/analytics/simple-bar-chart.tsx`, `frontend/src/app/admin/analytics/page.tsx`, `frontend/src/app/client/analytics/page.tsx`, `frontend/src/app/vendor/analytics/page.tsx`
- **Frontend modified:** `frontend/src/components/profiles/profile-shell.tsx`
- **Documentation:** `docs/API_DOCUMENTATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `PROJECT_REVIEW.md`

### Exact Verification Results
- **Alembic:** `alembic heads` → `0015_phase13_writing_language (head)`
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:**
  - Full suite run: `pytest -q` → `75 passed, 2 skipped, 2 failed` (failures were only `ServiceArea(pin_code=...)` kwarg in the new test fixture)
  - After fixing `ServiceArea` fixture kwarg: `pytest tests/test_phase13_analytics_and_language.py -v` → **`2 passed, 1 warning in 3.29s`**
  - Skipped: `2` in `test_phase11_postgres_integration.py` (`TEST_POSTGRES_URL` not configured locally).
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Tests:** `npm run test` → **`13 passed (13)` files / `27 passed (27)` tests**
- **Frontend Build:** `npm run build` → **`45/45` static pages generated**, exit `0`

### Remaining Limitations & Staging Requirements
- Live PostgreSQL migration (`0001`→`0015`), Redis, S3, ClamAV, and `terraform validate` remain externally blocked until staging infrastructure is available.
- No Git operations were performed. Phase 14 has not been started.

---

## Phase 13 — Final Gap Closure & Full Regression Verification

### Summary
Closed the remaining Phase 13 acceptance gaps and ran the complete backend and frontend verification suites (no targeted-only shortcut):
1. **Mandatory `writing_language` on new quotation requests:** Changed `QuotationRequestCreate.writing_language` to required `Literal["HINDI", "ENGLISH"]` (rejects missing or `null` values with HTTP `422`; preserves `NULL` only on historical DB records). Updated the client quotation creation UI (`frontend/src/app/client/quotations/new/page.tsx`) with an explicit required selector (`Select writing language...`, `Hindi`, `English`) and no silent default.
2. **Verified writer profile language management:** Confirmed `frontend/src/app/vendor/profile/edit/page.tsx` already supports selecting Hindi only, English only, both, and updating later via the existing `PUT /api/v1/vendor/profile/languages` endpoint and `vendor_languages` table (no duplicate storage).
3. **Completed role-scoped analytics API coverage:** Added the 7 remaining sub-route wrappers in `backend/app/api/v1/endpoints/analytics.py`:
   - `GET /api/v1/analytics/admin/clients` (`ADMIN`)
   - `GET /api/v1/analytics/admin/vendors` (`ADMIN`)
   - `GET /api/v1/analytics/client/orders` (`CLIENT`, own data)
   - `GET /api/v1/analytics/client/spending` (`CLIENT`, own data)
   - `GET /api/v1/analytics/vendor/orders` (`VENDOR`, own data)
   - `GET /api/v1/analytics/vendor/earnings` (`VENDOR`, own data)
   - `GET /api/v1/analytics/vendor/performance` (`VENDOR`, own data)
4. **Updated existing quotation fixtures & added regression tests:** Updated Phase 5, 6, 7, and 8 quotation integration tests to specify `writing_language` and configure `VendorLanguage`. Added assertions in `backend/tests/test_phase13_analytics_and_language.py` for missing/`null` `writing_language` (`422`) and all 7 new analytics endpoints plus RBAC isolation (`403`).

### Exact Files Changed
- `backend/app/schemas/pricing.py`
- `backend/app/api/v1/endpoints/analytics.py`
- `frontend/src/lib/api/pricing.ts`
- `frontend/src/app/client/quotations/new/page.tsx`
- `backend/tests/test_phase5_pricing.py`
- `backend/tests/test_phase6_orders.py`
- `backend/tests/test_phase7_chat_and_files.py`
- `backend/tests/test_phase8_quotation_location_integration.py`
- `backend/tests/test_phase13_analytics_and_language.py`
- `docs/API_DOCUMENTATION.md`
- `PROJECT_REVIEW.md`

### Exact Full-Suite Verification Results
- **Alembic:** `alembic heads` → `0015_phase13_writing_language (head)`
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests (Full Suite):** `pytest -q` → **`77 passed, 2 skipped, 1 warning in 96.48s (0:01:36)`**
  - Skipped: `2` in `test_phase11_postgres_integration.py` (`TEST_POSTGRES_URL` not configured locally).
  - Warning: `StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`.
- **Frontend Typecheck:** `npm run typecheck` (`tsc --noEmit`) → exit `0`
- **Frontend Lint:** `npm run lint` (`next lint`) → `✔ No ESLint warnings or errors`
- **Frontend Tests (Full Suite):** `npm run test` (`vitest run`) → **`13 passed (13)` files / `27 passed (27)` tests** in `4.49s`
- **Frontend Build:** `npm run build` (`next build`) → **`45/45` static pages generated**, exit `0`

### Remaining Limitations & Staging Requirements
- Live PostgreSQL migration (`0001`→`0015`) and concurrent two-session locking tests remain externally blocked until `TEST_POSTGRES_URL` / staging PostgreSQL is available.
- Live Redis, S3, ClamAV, and `terraform validate` remain externally blocked until staging infrastructure is available.
- No Git operations were performed. Phase 14 has not been started.

---

## Phase 13 — Analytics Financial Accuracy Correction

### Summary
Corrected financial analytics accuracy in `backend/app/services/analytics.py` without modifying immutable ledger workflows or existing response keys:
1. **Date-filtered platform commission (`platform_commission_earned`):** Replaced lifetime `get_account_balance()` with `_get_account_balance_in_range()` querying `LedgerLine` joined to `JournalEntry` on `PLATFORM_COMMISSION_REVENUE_CODE` filtered by `JournalEntry.created_at`. Respects `REVENUE` direction (`CREDIT - DEBIT`) with `Decimal` / `q2()` rounding; returns exact lifetime balance when no date range is provided.
2. **Accurate pending payouts (`pending_payouts`):** Stopped equating `pending_payouts` to `vendor_net_payable`.
   - `vendor_net_payable`: cumulative outstanding `WRITER_PAYABLE:*` ledger liability balance (unpaid earnings owed to vendors).
   - `pending_payouts`: sum of actual `VendorPayout.amount` rows with status `ELIGIBLE` or `PROCESSING`, filtered by `VendorPayout.created_at`.
   - `payouts_completed`: sum of actual `VendorPayout.amount` rows with status `PAID`, filtered by `VendorPayout.created_at`.
   - Paid payouts are never double-counted in `pending_payouts`.
3. **Consistent date filtering (`created_at`):**
   - Admin finance: `payment_status_counts` now filters on `ManualPayment.created_at`.
   - Client analytics: `pending_payments` now filters on `ManualPayment.created_at`; `refunds_paid` now filters on `ManualRefund.created_at`.
   - Vendor analytics: `payouts_completed` now filters on `VendorPayout.created_at`.

### Exact Files Changed
- `backend/app/services/analytics.py`
- `backend/tests/test_phase13_analytics_and_language.py`
- `docs/API_DOCUMENTATION.md`
- `PROJECT_REVIEW.md`

### Tests Added
- `test_financial_analytics_date_filtering_commission_and_payout_accuracy` in `backend/tests/test_phase13_analytics_and_language.py`: covers commission journal entries inside/outside the period, pending (`ELIGIBLE`/`PROCESSING`) vs. completed (`PAID`) payouts vs. `WRITER_PAYABLE` balance, client refunds inside/outside period, client pending payment date filtering, admin `payment_status_counts` date filtering, vendor payout date filtering, lifetime totals without date filters, and Decimal precision with no double counting.

### Exact Full-Suite Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests (Full Suite):** `pytest -q` → **`78 passed, 2 skipped, 1 warning in 86.46s (0:01:26)`**
  - Skipped: `2` in `test_phase11_postgres_integration.py` (`TEST_POSTGRES_URL` not configured locally).
- **Frontend Typecheck:** `npm run typecheck` (`tsc --noEmit`) → exit `0`
- **Frontend Lint:** `npm run lint` (`next lint`) → `✔ No ESLint warnings or errors`
- **Frontend Tests (Full Suite):** `npm run test` (`vitest run`) → **`13 passed (13)` files / `27 passed (27)` tests** (`3.87s`)
- **Frontend Build:** `npm run build` (`next build`) → **`45/45` static pages generated**, exit `0`

### Remaining Limitations
- Live PostgreSQL, Redis, S3, ClamAV, and `terraform validate` remain externally blocked until staging infrastructure is available.
- No Git operations were performed. Phase 14 has not been started.

---

## Phase 14 — Reviews & Ratings, Production Landing Page, Announcements UI & Browser E2E

### Summary
Implemented Phase 14 as one unified phase:
1. **Verified Reviews & Ratings:** Migration `0016_phase14_reviews_and_ratings`, `OrderReview` model (`UNIQUE(order_id)`, `CHECK rating BETWEEN 1 AND 5`), `POST /orders/{order_id}/review`, **7-day editing window** via `PATCH /orders/{order_id}/review`, single vendor reply, Phase 12 moderation reuse (`ORDER_REVIEW` + `AdminAuditEvent` with mandatory reason), bulk N+1-free rating aggregation on `/writers` and `/writers/{vendor_id}`, and plain-text anonymized public display.
2. **Production Public Landing Page:** Replaced `frontend/src/app/page.tsx` and removed remaining Phase 1 placeholder text from `public-layout.tsx`, `site.ts`, and `layout.tsx`. Communicates real Indore service area, Hindi & English matching, manual payment verification, and verified-order reviews with zero fabricated stats, ratings, testimonials, or certifications.
3. **Client/Vendor/Public Announcements UI:** Added reusable dismissible `<AnnouncementsBanner />` wired to existing `GET /api/v1/announcements` on `/`, Client portal, and Vendor portal.
4. **Playwright Browser E2E Suite:** Added `@playwright/test`, `frontend/playwright.config.ts`, `frontend/e2e/marketplace-journeys.spec.ts`, and isolated temp-file SQLite server `backend/scripts/e2e_server.py`. Executed in real headless Chromium.

### Exact Files Created / Modified
- **Backend created:** `backend/app/models/review.py`, `backend/alembic/versions/0016_phase14_reviews_and_ratings.py`, `backend/app/schemas/review.py`, `backend/app/services/reviews.py`, `backend/app/api/v1/endpoints/reviews.py`, `backend/tests/test_phase14_reviews.py`, `backend/scripts/e2e_server.py`
- **Backend modified:** `backend/app/models/__init__.py`, `backend/app/models/admin_ops.py`, `backend/app/schemas/admin_ops.py`, `backend/app/api/v1/endpoints/admin_ops.py`, `backend/app/api/v1/router.py`, `backend/app/schemas/writers.py`, `backend/app/api/v1/endpoints/writers.py`
- **Frontend created:** `frontend/src/lib/api/reviews.ts`, `frontend/src/lib/api/reviews.test.ts`, `frontend/src/components/shared/announcements-banner.tsx`, `frontend/src/components/reviews/order-review-card.tsx`, `frontend/src/components/reviews/writer-reviews-section.tsx`, `frontend/playwright.config.ts`, `frontend/e2e/marketplace-journeys.spec.ts`
- **Frontend modified:** `frontend/src/app/page.tsx`, `frontend/src/app/layout.tsx`, `frontend/src/config/site.ts`, `frontend/src/components/layouts/public-layout.tsx`, `frontend/src/components/profiles/profile-shell.tsx`, `frontend/src/components/writers/writer-card.tsx`, `frontend/src/lib/api/writers.ts`, `frontend/src/app/client/orders/[order_id]/page.tsx`, `frontend/src/app/vendor/orders/[order_id]/page.tsx`, `frontend/src/app/writers/[vendor_id]/page.tsx`, `frontend/src/app/admin/moderation/page.tsx`, `frontend/package.json`, `frontend/package-lock.json`
- **Docs updated:** `docs/API_DOCUMENTATION.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `PROJECT_REVIEW.md`

### Exact Verification Results
- **Alembic:** `alembic heads` → `0016_phase14_reviews_and_ratings (head)`
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`79 passed, 2 skipped, 1 warning in 66.23s (0:01:06)`** (`2` skipped: `test_phase11_postgres_integration.py` awaiting `TEST_POSTGRES_URL`)
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Unit Tests:** `npm run test` → **`14 passed (14)` files / `29 passed (29)` tests** (`4.91s`)
- **Frontend Build:** `npm run build` → **`45/45` static pages generated**, exit `0`
- **Playwright Browser E2E (real headless Chromium):** `npx playwright test` → **`2 passed (50.6s)`**

### Remaining Manual Validation Requirements
- Live PostgreSQL migration (`0001`→`0016`) and concurrent two-session row-locking tests (`TEST_POSTGRES_URL`).
- Live Redis, AWS S3, ClamAV (`clamd`), `terraform validate`, and RDS PITR backup/restore drill in staging.
- No Git operations were performed. Phase 15 has not been started.

---

## Phase 15 — Task 1: Database Production Validation

### Summary
Completed focused database production validation (no Redis/S3/ClamAV/Terraform/frontend/Git changes):
1. **Alembic chain & offline PostgreSQL DDL compilation:** Confirmed single linear head `0016_phase14_reviews_and_ratings` (`0001`→`0016`). Ran `alembic upgrade head --sql` and `alembic downgrade 0016_phase14_reviews_and_ratings:base --sql` against `PostgresqlImpl`: upgrade generated `1,523` lines (`68` `CREATE TABLE` / `CREATE UNIQUE INDEX` / `ALTER TABLE ... ADD CONSTRAINT` ops) with zero SQLite-only artifacts; downgrade generated `336` lines cleanly.
2. **Engine, pooling & transaction hardening:** Added `db_pool_timeout_seconds` (default `30`, `5..120`) and `db_pool_recycle_seconds` (default `1800`, `60..7200`) to `Settings`; guarded QueuePool args for non-SQLite URLs; added explicit `session.rollback()` on unhandled exceptions in `get_db()`.
3. **Expanded PostgreSQL integration suite:** Expanded `backend/tests/test_phase11_postgres_integration.py` from 2 to 6 tests covering full upgrade/downgrade/upgrade, `FOR UPDATE` planner path, two-session `NOWAIT` lock contention, ledger `UNIQUE` & `CHECK (amount > 0)` + rollback safety, `OrderReview` FK & `CHECK (rating 1..5)`, and connection failure `OperationalError`. All 6 honestly skip when `TEST_POSTGRES_URL` is unset.
4. **Performance & security findings:** Confirmed zero raw string-interpolated SQL in `backend/app/`, zero hardcoded DB credentials, safe `GET /api/v1/health` output, and existing bulk `GROUP BY` N+1 protections in `capacity.py` and `reviews.py`.

### Exact Files Changed
- `backend/app/core/config.py`
- `backend/app/db/session.py`
- `backend/tests/test_phase11_postgres_integration.py`
- `docs/DATABASE_SCHEMA.md`
- `docs/SECURITY.md`
- `PROJECT_REVIEW.md`

### Exact Verification Results
- **Alembic heads:** `0016_phase14_reviews_and_ratings (head)`
- **Offline PostgreSQL DDL:** `alembic upgrade head --sql` exit `0` (`1,523` lines); `alembic downgrade 0016_phase14_reviews_and_ratings:base --sql` exit `0` (`336` lines)
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`79 passed, 6 skipped, 1 warning in 63.95s (0:01:03)`**
  - Skipped: `6` in `test_phase11_postgres_integration.py` (awaiting live `TEST_POSTGRES_URL`).
  - Warning: `StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`.
- **Frontend checks:** Not run (zero frontend files changed).

### Remaining Manual Steps (External Infrastructure Required)
- Provision isolated PostgreSQL 16 test/staging DB (`psql` / `docker` / RDS are not installed locally).
- Set `TEST_POSTGRES_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<test_db>` and run `pytest tests/test_phase11_postgres_integration.py -v`.
- Enforce `sslmode=require`, least-privilege app DB role (separate from migration DDL role), `DB_ECHO=false`, and RDS PITR restore drill before production launch.
- No Git operations were performed. Stopped awaiting approval for Phase 15 Task 2.

---

## Phase 15 — Task 2: Redis & Background Infrastructure Production Validation

### Summary
Audited and hardened Redis rate-limiting infrastructure and documented cache & background-job architecture (no AWS/S3/ClamAV/Terraform/frontend/Git changes):
1. **Redis scope & cache audit:** Verified Redis is used **only** for distributed sliding-window rate limiting (`RedisSlidingWindowRateLimiter`). No caching layer exists (intentionally avoided for strongly consistent financial, RBAC, order, and payment data).
2. **Background jobs audit:** Confirmed **zero** `BackgroundTasks`, `asyncio.create_task`, Celery, RQ, or APScheduler usage. Post-commit emails run synchronously with non-blocking error handling. Durable retry queues are not yet implemented (future recommendation: PostgreSQL outbox or SQS worker when volume justifies it).
3. **Redis lifecycle & resilience hardening (`backend/app/core/rate_limit.py`, `backend/app/main.py`):**
   - Added thread-safe lazy client init (`threading.Lock`) preventing duplicate pools on startup bursts.
   - Added explicit `retry_on_timeout=False`, `socket_keepalive=True`, `health_check_interval=30`, and configurable `socket_timeout_seconds` (`2.0`s default).
   - Added `ping()` and `close()` methods; wired `rate_limiter.close()` into FastAPI `lifespan()` shutdown.
   - Verified `pipeline(transaction=True)` executes `ZREMRANGEBYSCORE`, `ZCARD`, `ZADD`, `EXPIRE` atomically in a single `MULTI`/`EXEC` batch and removes rejected hits with `ZREM`.
   - Verified fail-closed HTTP `503` default (`RATE_LIMIT_FAIL_CLOSED=true`) and credential-free error logging.
4. **Separated unit/mocked vs. live Redis tests:**
   - Added `backend/tests/test_phase15_redis_unit.py` (4 unit/mocked tests covering timeouts, thread-safe single-client init, `close()`, `ping()`, fail-closed/recovery without secret leaks, and fail-open fallback).
   - Added `backend/tests/test_phase15_redis_integration.py` (5 live Redis tests honestly skipped when `TEST_REDIS_URL` is unset: ping/429, user/IP isolation, TTL expiry, concurrent exact limit enforcement, unreachable `503`).

### Exact Files Changed
- `backend/app/core/rate_limit.py`
- `backend/app/main.py`
- `backend/tests/test_phase15_redis_unit.py`
- `backend/tests/test_phase15_redis_integration.py`
- `docs/SECURITY.md`
- `PROJECT_REVIEW.md`

### Exact Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`83 passed, 11 skipped, 1 warning in 62.69s (0:01:02)`**
  - Skipped: `6` in `test_phase11_postgres_integration.py` (awaiting `TEST_POSTGRES_URL`), `5` in `test_phase15_redis_integration.py` (awaiting `TEST_REDIS_URL`).
  - Warning: `StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`.
- **Frontend checks:** Not run (zero frontend files modified).

### Remaining Risks & Manual Steps
- `redis` package is in `backend/requirements.txt` but not installed in the local `.venv`; ensure staging/production builds install `requirements.txt`.
- Live Redis validation is **BLOCKED locally** (`redis-server`, `redis-cli`, `docker`, and `TEST_REDIS_URL` unavailable). Run `pytest tests/test_phase15_redis_integration.py -v` with `TEST_REDIS_URL=rediss://...` in staging.
- Configure AWS ElastiCache with TLS (`rediss://`), AUTH token, and private VPC security group access restricted to ECS tasks.
- No Git operations were performed. Stopped awaiting approval for Phase 15 Task 3.

---

## Phase 15 — Task 3: AWS S3 & ClamAV Production Validation

### Summary
Audited and hardened file storage (`S3StorageBackend`), `ClamAVSocketScanner`, and all 5 upload endpoints (no Terraform/deployment/monitoring/frontend/Git changes):
1. **Scan-before-save verified across 5/5 upload endpoints:** `chat.py`, `client_profile.py`, `vendor_profile.py`, `media.py`, and `manual_payments.py` all run validation (empty check, size cap, MIME allowlist, extension match, magic bytes) and `scan_upload_or_reject()` **before** `storage.save()`.
2. **S3 hardening (`backend/app/services/storage.py`):**
   - Configured bounded `botocore.config.Config(connect_timeout=5, read_timeout=15, retries={"max_attempts": 2, "mode": "standard"})`.
   - Wrapped `save()`, `read()`, `delete()`, and `generate_presigned_download_url()` in safe error handling returning HTTP `503`/`404` without exposing credentials or internal stack traces.
   - Strengthened `_validate_key()` to block leading slashes, `..`, backslashes, null bytes (`\x00`), and ASCII control chars.
   - Clamped presigned URL expiration TTL to `30..3600` seconds.
3. **ClamAV detail hygiene (`backend/app/services/malware_scanner.py`):** Replaced raw `f"Scanner unreachable: {exc}"` with generic `"Scanner unreachable or timed out."` to avoid leaking host/IP/port details. Preserved strict fail-closed HTTP `422` (`INFECTED`) and `503` (`SCAN_FAILED` / unconfigured in production).
4. **Separated mocked vs. live integration tests:**
   - Added `backend/tests/test_phase15_s3_clamav_unit.py` (3 mocked unit tests covering key safety, S3 error modes, TTL bounds, ClamAV timeout/fragmented-incomplete fail-closed, production unconfigured `503`, and infected `422`).
   - Added `backend/tests/test_phase15_s3_clamav_integration.py` (2 live tests honestly skipped locally until `TEST_S3_BUCKET` and `TEST_CLAMAV_HOST` are set).

### Exact Files Changed
- `backend/app/services/storage.py`
- `backend/app/services/malware_scanner.py`
- `backend/tests/test_phase15_s3_clamav_unit.py`
- `backend/tests/test_phase15_s3_clamav_integration.py`
- `docs/SECURITY.md`
- `PROJECT_REVIEW.md`

### Exact Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → initially 1 E501 in `test_phase15_s3_clamav_integration.py:47`; fixed and confirmed `All checks passed!`
- **Backend Tests:** `pytest -q` → **`86 passed, 13 skipped, 1 warning in 63.51s (0:01:03)`**
  - Skipped: `6` PostgreSQL (`TEST_POSTGRES_URL`), `5` Redis (`TEST_REDIS_URL`), `2` S3/ClamAV (`TEST_S3_BUCKET` / `TEST_CLAMAV_HOST`).
  - Warning: `StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`.
- **Frontend checks:** Not run (zero frontend files modified).

### Remaining Manual Validation Steps
- Provision an isolated private S3 bucket (public access blocked, TLS-only policy, KMS encryption) + ECS task IAM role (`s3:PutObject`, `s3:GetObject`, `s3:DeleteObject`, `kms:GenerateDataKey`, `kms:Decrypt`) and run `pytest tests/test_phase15_s3_clamav_integration.py -v` with `TEST_S3_BUCKET` and `TEST_AWS_REGION`.
- Provision `clamd` inside private VPC and run `pytest tests/test_phase15_s3_clamav_integration.py -v` with `TEST_CLAMAV_HOST` (tests clean fixture + harmless EICAR test string).
- No Git operations were performed. Stopped awaiting approval for Phase 15 Task 4.

---

## Phase 15 — Task 4: Terraform & AWS Infrastructure Validation

### Summary
Audited and hardened all Terraform files under `infrastructure/terraform/` (no app code changes, no AWS provisioning, no Git operations):
1. **Networking (`networking.tf`):** Added `aws_route_table.public` + `aws_route_table_association.public` for the IGW, and added `aws_security_group.clamav` restricting TCP `3310` strictly to `aws_security_group.ecs.id` with HTTPS-only `freshclam` egress.
2. **S3 governance (`s3_kms.tf`):** Added `aws_s3_bucket_ownership_controls` (`BucketOwnerEnforced`) and `aws_s3_bucket_lifecycle_configuration` (7-day multipart cleanup, 90-day noncurrent version expiration) alongside existing public access block, versioning, KMS encryption, and TLS-only policy.
3. **IAM & ECS (`ecs_iam.tf`):** Added `kms:Decrypt` (scoped to `aws_kms_key.data.arn`) to `ecs_secrets_read`, added `AWS_REGION` env var, and added container `healthCheck` targeting `/api/v1/health`.
4. **Remote state documentation (`versions.tf`):** Documented encrypted S3 remote backend block (`encrypt = true`, `use_lockfile = true`) for staging/production applies.
5. **Audit confirmed:** Zero `publicly_accessible = true`, zero SSH port `22`, zero hardcoded credentials, zero wildcard IAM resources on task/exec roles, KMS rotation enabled, RDS Multi-AZ & deletion protection enabled in production, Redis encryption in transit & at rest enabled.

### Exact Files Changed
- `infrastructure/terraform/versions.tf`
- `infrastructure/terraform/networking.tf`
- `infrastructure/terraform/s3_kms.tf`
- `infrastructure/terraform/ecs_iam.tf`
- `docs/SECURITY.md`
- `PROJECT_REVIEW.md`

### Validation Results & Blockers
- **Terraform CLI validation:** **BLOCKED locally** — `terraform`, `tofu`, `tflint`, `checkov`, and `aws` CLI are not installed on this machine. Therefore `terraform fmt -check -recursive`, `terraform init -backend=false`, `terraform validate`, `terraform providers`, and `terraform plan` could not be executed.
- **Static HCL check (PowerShell):** All 7 `.tf` files have balanced braces; zero hits for `publicly_accessible = true`, SSH port `22`, `AKIA*` keys, or hardcoded passwords.
- **Backend/frontend tests:** Not run (zero application files modified).

### Cost & Architecture Risks (Not Yet Provisioned)
- **NAT Gateway:** Not yet added in `networking.tf` — required in private subnets for ECS egress to Secrets Manager/S3/ECR/ClamAV `freshclam` (~`$32–35/mo` per AZ plus data processing) OR use VPC Endpoints (S3 Gateway endpoint is free; ECR/Logs/Secrets Manager interface endpoints add ~`$7/mo` per AZ each).
- **Production Multi-AZ:** RDS Multi-AZ and 2-node ElastiCache Redis roughly double DB/cache monthly costs in `production` compared to single-AZ `staging` (expected trade-off for HA).
- **ElastiCache AUTH:** Add Secrets Manager-managed `auth_token` (or RBAC user group) in staging/production without committing tokens to HCL or state.
- **Manual steps before apply:** Install Terraform `>= 1.6.0`, run `terraform fmt -check -recursive`, `terraform init -backend=false`, `terraform validate`, configure remote encrypted S3 state, add NAT/VPC endpoints + ALB/ECS service + ClamAV service definition, and review `terraform plan`.
- No Git operations were performed. Stopped awaiting approval for Phase 15 Task 5.

---

## Phase 15 — Task 5: Comprehensive Security Audit & Hardening

### Executive Summary
Completed application-wide security audit (AST CSRF check, dangerous-pattern scan, headers, production startup safety, dependency audit) and implemented targeted hardening fixes (no Terraform/AWS/Git changes):
1. **AST CSRF Audit:** 100% of authenticated state-changing endpoints enforce `verify_csrf_token`. Only the 9 intentional pre-session/unauthenticated/read-only-POST routes omit it (`register`, `login`, `verify-email`, `resend-verification`, `forgot-password`, `reset-password`, `oauth/google/callback` [signed `state` cookie], `service-areas/validate`, `pricing/estimate`).
2. **Dangerous Pattern Scan:** Zero occurrences of `dangerouslySetInnerHTML`, `innerHTML`, `eval()`, `pickle`, `yaml.load`, `shell=True`, `verify=False`, `localStorage`, `sessionStorage`, or static `AKIA*` AWS keys across `backend/app/` and `frontend/src/`.
3. **Vulnerabilities Found & Fixed:**
   - **MEDIUM — Unsanitized `X-Request-ID` header (`backend/app/core/security.py`):** Client-supplied values are now validated against `^[A-Za-z0-9._-]{1,64}$`; invalid values are replaced with a fresh UUIDv4.
   - **LOW — Missing API CSP & COOP/CORP headers (`backend/app/core/security.py`, `frontend/next.config.ts`):** Added `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` on `/api/*` responses and `Cross-Origin-Opener-Policy: same-origin` / `Cross-Origin-Resource-Policy: same-site` on both backend and frontend.
   - **HIGH — Missing fail-fast production startup guard (`backend/app/main.py`):** Added `_validate_production_settings()` rejecting `APP_DEBUG=true`, `FILE_ALLOW_UNSCANNED_DOWNLOADS=true`, missing/short `JWT_SECRET_KEY` (`< 32` chars), missing `DATABASE_URL`, or wildcard `*` CORS when `APP_ENV=production`.
4. **Dependency Audit (`npm audit` / `pip`):**
   - `npm audit`: `5` total (`next` moderate direct, `postcss` high transitive, `vitest` critical dev-only, `tinypool` critical dev-only, `@vitest/mocker` moderate dev-only) — deferred from blind major-version upgrades to avoid regressions on Next.js 15 / Vitest 3.
   - `pip-audit`: not installed locally. Key security packages confirmed installed: `argon2-cffi 25.1.0`, `cryptography 51.0.1`, `PyJWT 2.15.1`, `fastapi 0.170.3`, `starlette 1.11.2`.

### Exact Files Changed
- `backend/app/core/security.py`
- `backend/app/main.py`
- `frontend/next.config.ts`
- `backend/tests/test_phase15_security_audit.py`
- `docs/SECURITY.md`
- `PROJECT_REVIEW.md`

### Exact Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → initially 1 E501 in `test_phase15_security_audit.py:32`; fixed and confirmed `All checks passed!`
- **Backend Tests:** `pytest -q` → **`88 passed, 13 skipped, 1 warning in 90.25s (0:01:30)`**
  - Skipped: `6` PostgreSQL, `5` Redis, `2` S3/ClamAV (awaiting live staging env vars).
  - Warning: `StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`.
- **Frontend Typecheck:** `npm run typecheck` → exit `0`
- **Frontend Lint:** `npm run lint` → `✔ No ESLint warnings or errors`
- **Frontend Unit Tests:** `npm run test` → **`14 passed (14)` files / `29 passed (29)` tests** (`5.64s`)
- **Frontend Build:** `npm run build` → **`45/45` static pages generated**, exit `0`

### Remaining Risks & Manual Requirements
- Review/plan targeted patch upgrades for `next` (moderate) and `vitest` (critical, dev-only) in a dedicated maintenance window.
- Run `pip-audit` in CI/staging.
- Complete live staging validation for PostgreSQL, Redis, S3, ClamAV, and Terraform before production launch.
- No Git operations were performed. Stopped awaiting approval for Phase 15 Task 6.

---

## Phase 15 — Task 6: Performance & Load Testing

### Summary
Performed local performance baseline, SQL query-count audit, controlled concurrency sweep (1 → 25 virtual users), N+1 fix, and added repeatable performance regression tests (full details in `docs/PERFORMANCE_REPORT.md`):
1. **Confirmed N+1 bottleneck eliminated (`backend/app/services/analytics.py`):** Replaced per-account `get_account_balance()` loop across `WRITER_PAYABLE:%` accounts with a single aggregate `GROUP BY LedgerLine.direction` query.
   - `GET /api/v1/analytics/admin/finance`: SQL queries dropped **`54` → `14` (−74.1%, now O(1))**, P50 **`34.58` → `23.66` ms (−31.6%)**, P95 **`81.19` → `30.44` ms (−62.5%)**, P99 **`92.18` → `31.87` ms (−65.4%)**.
2. **All other core endpoints confirmed O(1):** `health` (`0` queries), `/writers` (`8`), `/writers/{id}` (`8`), `/writers/{id}/reviews` (`4`), `/client/orders` (`18`), `/admin/overview` (`17`).
3. **Repeatable benchmark & regression test:** Added `backend/scripts/perf_benchmark.py` and `backend/tests/test_phase15_performance.py` asserting bounded O(1) query counts (`/writers <= 12`, `/analytics/admin/finance <= 20` across 15 writers), exact `Decimal` payable total (`2700.00`), and `page_size=200` rejection (`422`).
4. **Frontend bundles reviewed (no frontend files modified):** Shared First Load JS `103 kB`; `/` `999 B` (`124 kB` total); `/writers` `11.6 kB` (`134 kB` total); largest route `/client/orders/[order_id]` `9.96 kB` (`190 kB` total).

### Exact Files Changed
- `backend/app/services/analytics.py`
- `backend/scripts/perf_benchmark.py`
- `backend/tests/test_phase15_performance.py`
- `docs/PERFORMANCE_REPORT.md`
- `PROJECT_REVIEW.md`

### Exact Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → initially 3 issues in `perf_benchmark.py`; fixed and confirmed clean.
- **Backend Tests:** `pytest -q` → **`89 passed, 13 skipped, 1 warning in 73.07s (0:01:13)`**
  - Skipped: `6` PostgreSQL, `5` Redis, `2` S3/ClamAV (awaiting live staging env vars).
  - Warning: `StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`.
- **Frontend checks:** Not run (zero frontend files modified).

### Remaining Limitations
- External load tools (`k6`, `locust`, `wrk`, `ab`), live PostgreSQL (`EXPLAIN ANALYZE`), Redis, S3, ClamAV, and CDN Core Web Vitals (LCP/CLS/INP) require staging infrastructure.
- No Git operations were performed. Stopped awaiting approval for Phase 15 Task 7.

---

## Phase 15 — Task 7: Monitoring, Observability & Disaster Recovery

### Summary
Implemented zero-dependency liveness/readiness probes, bounded-cardinality `ADMIN`-only application metrics, structured logging verification, and complete monitoring & disaster recovery runbooks (no AWS provisioning, no Terraform edits, no frontend edits, no Git operations):
1. **Health probes (`backend/app/api/v1/endpoints/health.py`):**
   - Preserved `GET /api/v1/health` (backward compatible).
   - Added `GET /api/v1/health/live` (pure process check, no external deps).
   - Added `GET /api/v1/health/ready` (checks DB `SELECT 1`, Redis `PING`, storage config, and scanner config; returns `503` on critical configured dependency outage without leaking secrets/IPs/credentials).
2. **Bounded-cardinality metrics (`backend/app/core/metrics.py`, `backend/app/core/security.py`, `backend/app/api/v1/endpoints/admin_ops.py`):**
   - Thread-safe `MetricsCollector` recording request totals, status classes (`2xx`/`3xx`/`4xx`/`5xx`), 4xx/5xx/429 counts, avg/max duration, and matched FastAPI route templates (`unmatched`/`other`, capped at `120` labels — never user IDs, order IDs, emails, or raw paths).
   - Exposed strictly behind `ADMIN` authentication at `GET /api/v1/admin/metrics`.
3. **Documentation:** Created `docs/MONITORING_AND_OBSERVABILITY.md` (proposed CloudWatch alarms, alerting thresholds, incident playbooks) and `docs/DISASTER_RECOVERY_RUNBOOK.md` (9-step PostgreSQL PITR restore runbook, Redis/S3 recovery, proposed/untested RTO/RPO targets).

### Exact Files Changed
- `backend/app/core/metrics.py` (new)
- `backend/app/api/v1/endpoints/health.py`
- `backend/app/core/security.py`
- `backend/app/api/v1/endpoints/admin_ops.py`
- `backend/tests/test_phase15_observability.py` (new)
- `docs/MONITORING_AND_OBSERVABILITY.md` (new)
- `docs/DISASTER_RECOVERY_RUNBOOK.md` (new)
- `PROJECT_REVIEW.md`

### Exact Verification Results
- **Backend Compile:** `python -m compileall -q app tests` → exit `0`
- **Backend Lint:** `ruff check .` → `All checks passed!`
- **Backend Tests:** `pytest -q` → **`91 passed, 13 skipped, 1 warning in 75.79s (0:01:15)`**
  - Skipped: `6` PostgreSQL, `5` Redis, `2` S3/ClamAV (awaiting live staging env vars).
  - Warning: `StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`.
- **Frontend checks:** Not run (zero frontend files modified).

### Remaining Live Validation & Staging Requirements
- Provision CloudWatch alarms from `docs/MONITORING_AND_OBSERVABILITY.md` in staging/production.
- Execute live RDS PITR restore drill, Redis failover drill, S3 version recovery drill, and ClamAV restart drill to validate proposed RTO/RPO targets.
- No Git operations were performed. Stopped awaiting approval for Phase 15 Task 8.

---

## Phase 15 — Task 8: Staging Deployment & Final Launch Verification

### Summary
Completed final local pre-deployment verification and created the comprehensive staging deployment report (`docs/STAGING_DEPLOYMENT_REPORT.md`). **No paid AWS resources were provisioned, no `terraform apply` was run, no Git operations were performed, and no Phase 16 work was started.**

### Exact Files Created / Modified
- `docs/STAGING_DEPLOYMENT_REPORT.md` (new — complete status table, exact commands, blockers & severity)
- `PROJECT_REVIEW.md` (cumulative Phase 15 Task 8 record)

### Exact Final Local Verification Results
- **CLI Availability:** `terraform`, `tofu`, `aws`, `docker`, `psql`, `redis-server`, `clamd`, `k6`, `locust`, `pip-audit` → all `NOT_INSTALLED`.
- **Backend:**
  - `alembic heads` → `0016_phase14_reviews_and_ratings (head)`
  - `python -m compileall -q app tests` → exit `0`
  - `ruff check .` → `All checks passed!`
  - `pytest -q` → **`91 passed, 13 skipped, 1 warning in 107.45s (0:01:47)`**
    - Skipped: `6` PostgreSQL, `5` Redis, `2` S3/ClamAV (honestly awaiting live staging env vars).
    - Warning: `StarletteDeprecationWarning` (`httpx` with `starlette.testclient`).
- **Frontend:**
  - `npm run typecheck` → exit `0`
  - `npm run lint` → `✔ No ESLint warnings or errors`
  - `npm run test` → **`14 passed (14)` files / `29 passed (29)` tests** (`5.33s`)
  - `npm run build` → **`45/45` static pages generated**, exit `0`
  - `npm audit` → `{"info":0,"low":0,"moderate":2,"high":1,"critical":2,"total":5}` (exit `1`)
- **Playwright Browser E2E (real headless Chromium):**
  - `npx playwright test` → **`2 passed (56.1s)`**

### Final Launch-Readiness Assessment
**READY FOR STAGING PROVISIONING — NOT YET READY FOR PRODUCTION LAUNCH.**
- All application code across Phases 1–14 and all local hardening/observability/performance/E2E checks from Phase 15 Tasks 1–8 passed.
- Production cutover remains gated on provisioning isolated AWS staging infrastructure, executing `terraform init/validate/plan`, running the 13 live integration tests (PostgreSQL, Redis, S3, ClamAV), running staging `k6`/`locust` load tests, completing RDS PITR/S3/Redis recovery drills, running `pip-audit`, and triaging the `5` `npm audit` advisories.
- Stopped after Phase 15 Task 8 awaiting review.

---

## Staging Track — Task 1: Staging Infrastructure Setup & Deployment Preparation

### Summary
Prepared the staging infrastructure deployment blueprint, audited Docker/Amplify configs, added `backend/.dockerignore`, documented exact missing Terraform components, and produced an estimated single-AZ AWS staging cost breakdown (`docs/STAGING_INFRASTRUCTURE_SETUP.md`). **No AWS resources were provisioned, no `terraform apply` was run, and no Git operations were performed.**

### Exact Files Created / Modified
- `backend/.dockerignore` (new — prevents `.env`, `.venv/`, `storage_uploads/`, `tests/`, `scripts/`, and caches from entering Docker build context)
- `docs/STAGING_INFRASTRUCTURE_SETUP.md` (new — architecture, CLI status, Terraform gap table, Docker audit, env vars, cost estimates, pre-deployment steps)
- `PROJECT_REVIEW.md` (cumulative update)

### Key Findings
- `terraform`, `docker`, and `aws` CLI are **not installed** locally (`docker build`, `terraform validate/plan` remain blocked locally).
- `backend/Dockerfile` is multi-stage, non-root (`appuser` UID `10001`), with `HEALTHCHECK` on `/api/v1/health`.
- Missing Terraform components explicitly documented: NAT Gateway/VPC Endpoints, ALB+ACM HTTPS listener+target group (`/api/v1/health/ready`), ECR repository, Backend & ClamAV ECS services + private DNS, Secrets Manager `secrets` block in `ecs_iam.tf`, Redis `auth_token`, and CloudWatch alarms.
- Estimated single-AZ AWS staging cost (`ap-south-1`): **`~$158–214 / mo`** (estimate only, not actual billing).
- Stopped after Staging Track Task 1 awaiting review.

---

## Vercel + Supabase (₹0) Migration Audit

### Summary
Completed a read-only architectural migration audit evaluating Vercel Hobby + Supabase Free (`₹0`) for Assignment Wale Phases 1–15 (`docs/VERCEL_SUPABASE_MIGRATION_BLUEPRINT.md`). **No code was modified, no migrations were created/run, no cloud resources were provisioned, and no Git operations were performed.**

### Key Findings
- **Verdict:** **Viable for non-commercial staging/demo only — NOT compliant or safe for ₹0 commercial production.**
- **Critical Blockers:**
  1. **Vercel Hobby bans commercial use** (personal/non-commercial only per Vercel ToS).
  2. **ClamAV (`clamd` TCP `3310`) cannot run on Vercel or Supabase** — fail-closed uploads return `503` without an external scanner host.
  3. **Supabase Free has zero automated backups/PITR** and **auto-pauses after 7 days of inactivity** (unsafe for immutable financial ledgers).
  4. **Vercel `4.5 MB` serverless body limit** conflicts with existing `5–20 MB` upload caps (requires signed direct-to-storage upload URLs).
- **What migrates cleanly:** All 16 Alembic migrations (`0001`→`0016`) via Supavisor (port `6543`, `NullPool`, `prepare_threshold=None`), existing Argon2id/JWT/RBAC/CSRF auth (no need to rewrite to Supabase Auth), double-entry accounting, and Next.js 15 frontend (`NEXT_PUBLIC_API_BASE_URL=/api/v1` via same-origin rewrites).
- **New adapters proposed (not yet implemented):** `SupabaseStorageBackend` and `PostgresSlidingWindowRateLimiter` behind existing `StorageBackend` / `RateLimiterBackend` Protocols.

### Files Created / Modified
- `docs/VERCEL_SUPABASE_MIGRATION_BLUEPRINT.md` (new)
- `PROJECT_REVIEW.md` (cumulative update)
- Stopped after migration audit awaiting review.

---

## Supabase PostgreSQL / Supavisor Connection Compatibility

### Summary
Implemented serverless Supabase PostgreSQL connection compatibility while preserving all existing Phase 1–15 functionality, auth, RBAC, models, migrations, and local SQLite test behavior. **No migrations were run, no live Supabase connection was attempted, no frontend files were changed, and no Git operations were performed.**

### Exact Files Changed
- `backend/app/core/config.py` (added `normalize_database_url()`, `alembic_database_url`, `db_pool_mode`, `db_disable_prepared_statements`, and field validators on both URL fields)
- `backend/app/db/session.py` (added `NullPool` mode omitting QueuePool kwargs, `prepare_threshold=None` for `psycopg` 3 when `db_disable_prepared_statements=true`, and defensive URL normalization)
- `backend/alembic/env.py` (prefers normalized `ALEMBIC_DATABASE_URL` over runtime `DATABASE_URL`; preserves `pool.NullPool`)
- `backend/tests/test_supabase_db_compat.py` (new — 5 unit tests covering scheme normalization, SSL query preservation, `QueuePool` mode, `NullPool` mode, `prepare_threshold=None`, and Alembic URL selection)
- `docs/VERCEL_SUPABASE_MIGRATION_BLUEPRINT.md` (updated Section 5A with implemented behavior)
- `PROJECT_REVIEW.md` (cumulative update)

### Exact Verification Results
- `python -m compileall -q app tests`: exit `0`
- `ruff check .`: **`All checks passed!`**
- `pytest -q`: **`96 passed, 13 skipped, 1 warning in 72.79s (0:01:12)`**
  - Passed: **5/5** in `test_supabase_db_compat.py` + all existing unit/API tests.
  - Skipped: `6` PostgreSQL, `5` Redis, `2` S3/ClamAV (awaiting live credentials).
  - Warning: `StarletteDeprecationWarning` (`httpx` with `starlette.testclient`).

### Remaining Manual Steps
- Configure the Supabase URLs in Vercel (runtime port `6543`) and local/CI migration env (`ALEMBIC_DATABASE_URL` port `5432`), then run `alembic upgrade head` and `pytest tests/test_phase11_postgres_integration.py -v` with `TEST_POSTGRES_URL`.

---

## Google OAuth Configuration Inspection (Read-Only)
- **Backend API endpoints (`backend/app/api/v1/endpoints/auth.py`):**
  - Start flow: `GET /api/v1/auth/oauth/google/start` (sets signed HttpOnly `acadly_oauth_state` cookie).
  - Exchange callback: `POST /api/v1/auth/oauth/google/callback` (called by frontend with `{ code, state }`).
  - Role onboarding: `POST /api/v1/auth/oauth/onboarding` (CSRF required).
- **Frontend redirect target (registered in Google Cloud Console):** `/auth/callback` (`frontend/src/app/auth/callback/page.tsx`).
- **Required env vars:** `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` (plus `FRONTEND_URL` for general links).
- **Local callback URL:** `http://localhost:3000/auth/callback`
- **Production callback URL format:** `https://<your-production-frontend-domain>/auth/callback` (must match `GOOGLE_REDIRECT_URI` and Google Cloud Console Authorized Redirect URIs identically).

### Google OAuth Local Configuration Verification
- **Env loading (no secrets printed/inspected):** `GOOGLE_CLIENT_ID_SET=True`, `GOOGLE_CLIENT_SECRET_SET=True`, `GOOGLE_REDIRECT_URI_MATCHES_LOCAL=True` (`http://localhost:3000/auth/callback`), `GOOGLE_OAUTH_CONFIGURED=True`.
- **Start endpoint smoke test (`TestClient`):** `GET /api/v1/auth/oauth/google/start` → HTTP `200`, `authorization_url` present, `acadly_oauth_state` HttpOnly cookie set.
- **OAuth pytest results:** `pytest tests/test_auth_and_rbac.py -k oauth -v` → **`3 passed, 17 deselected, 1 warning in 1.97s`** (`test_google_oauth_state_validation_and_onboarding`, `test_audit_events_for_logout_session_revocation_and_oauth_failures`, `test_rate_limits_on_verify_email_and_oauth_callback`).
- **Remaining manual steps:** Perform one live browser sign-in against Google Cloud Console using `http://localhost:3000/auth/callback` (with backend + frontend running and DB migrated); add the HTTPS production callback URL before launch.

---

## Alembic `alembic_version.version_num` Column Length Fix
- **Root cause:** Alembic defaults `alembic_version.version_num` to `VARCHAR(32)`, which fails on PostgreSQL when revision IDs exceed 32 characters (e.g., `0010_phase8_quotation_service_location` — 38 chars).
- **Changes implemented (no existing revision IDs changed, no migrations run, `backend/.env` untouched):**
  - `backend/alembic/env.py`: Added `ensure_alembic_version_table()` creating `alembic_version.version_num` as `VARCHAR(128)` on fresh PostgreSQL/SQLite databases, and non-destructively widening existing shorter PostgreSQL `alembic_version.version_num` columns via `ALTER TABLE "alembic_version" ALTER COLUMN version_num TYPE VARCHAR(128)`. Passed `version_table="alembic_version"` to `context.configure(...)`.
  - `backend/tests/test_supabase_db_compat.py`: Added `test_alembic_version_table_supports_long_revision_ids` verifying all revision IDs fit within `VARCHAR(128)` (with at least one > 32 chars), SQLite creates `VARCHAR(128)` and stores the longest ID, and PostgreSQL emits the non-destructive widening `ALTER TABLE`.
- **Verification:** `ruff check alembic\env.py tests\test_supabase_db_compat.py` → `All checks passed!`; `pytest tests\test_supabase_db_compat.py -v` → **`6 passed, 1 warning in 0.19s`**.
- **Remaining steps:** Run `alembic upgrade head` against the target Supabase PostgreSQL database (`ALEMBIC_DATABASE_URL`, port `5432`) when ready.

---

## Post-Migration Supabase PostgreSQL Integrity Audit (Read-Only)
- **Live PostgreSQL Schema Verification (no credentials exposed, no data altered):**
  - Dialect: **`postgresql`**
  - `alembic_version`: **`['0016_phase14_reviews_and_ratings']`** (`version_num VARCHAR(128)`)
  - Application tables: **`56` expected / `56` live** (`MISSING_TABLES=[]`, `EXTRA_TABLES=[]`)
  - Columns: **`MISSING_COLUMNS={}`**, **`EXTRA_COLUMNS={}`**
  - Constraints & indexes: **`121` foreign keys**, **`198` indexes**, **`32` unique constraints**, **`17` check constraints**
  - Invalid PostgreSQL constraints (`convalidated = false`): **`[]` (zero)**
- **Separate SQLite Backend Test Suite:**
  - `pytest -q` → **`97 passed, 13 skipped, 1 warning in 73.96s (0:01:13)`**
    - Skipped: `6` PostgreSQL (`TEST_POSTGRES_URL` not set), `5` Redis, `2` S3/ClamAV.
    - Warning: `StarletteDeprecationWarning` (`httpx` with `starlette.testclient`).
- **Verdict:** **PASS** — live Supabase PostgreSQL schema matches SQLAlchemy `Base.metadata` exactly with zero missing tables, zero missing columns, zero invalid constraints, and exact head revision `0016_phase14_reviews_and_ratings`.

---

## Vercel + Supabase Deployment Readiness Audit (Strict ₹0 Budget, Read-Only)
- **Verdict:** **Ready for personal/non-commercial staging/demo on Vercel Hobby + Supabase Free after adding `vercel.json`/`api/index.py` and same-origin rewrites. NOT compliant or safe for real commercial launch on ₹0.**
- **1. Next.js 15 Frontend:** Ready (`frontend/`, `npm run build` produces `45/45` static pages, shared First Load JS `103 kB`; `vercel.json` not yet present).
- **2. FastAPI Backend:** Ready for Python serverless runtime once `api/index.py` + `vercel.json` wrapper are added (currently absent; `uvicorn[standard]` unused on Vercel).
- **3. Build & Output:** Frontend: Root Directory `frontend`, Install `npm ci`, Build `npm run build`, Output `.next`. Backend: Python `3.12` ASGI entrypoint wrapping `app.main:app`.
- **4. Env Vars (names only):**
  - Frontend: `NEXT_PUBLIC_API_BASE_URL` (prefer `/api/v1` via same-origin rewrites).
  - Backend: `APP_ENV`, `APP_DEBUG=false`, `DATABASE_URL` (Supavisor port `6543`, `?sslmode=require`), `DB_POOL_MODE=null`, `DB_DISABLE_PREPARED_STATEMENTS=true`, `JWT_SECRET_KEY`, `CORS_ALLOWED_ORIGINS`, `FRONTEND_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `RATE_LIMIT_BACKEND=memory` *(demo only)*, `STORAGE_BACKEND`, `MALWARE_SCAN_ENABLED`.
  - Migrations (local/CI only): `ALEMBIC_DATABASE_URL` (port `5432`, already migrated to `0016_phase14_reviews_and_ratings`).
- **5. OAuth Redirect:** Register `https://<staging-domain>/auth/callback` in Google Cloud Console and match `GOOGLE_REDIRECT_URI` identically.
- **6. Commercial-Use & Free-Tier Blockers:**
  - **Vercel Hobby strictly prohibits commercial use** (personal/non-commercial demo only; real commercial launch violates ToS).
  - **Supabase Free** has zero automated backups/PITR and auto-pauses after `7` days of inactivity.
  - **Vercel `4.5 MB` request body limit** blocks `5–20 MB` uploads without direct signed URLs.
  - **ClamAV (`clamd` TCP `3310`) cannot run on Vercel/Supabase** — fail-closed uploads return `503` without an external scanner host.
  - **No free Redis** — process-local memory rate limiter is single-instance only (PostgreSQL-backed limiter adapter needed for distributed ₹0 limiting).
- **Manual Steps:** Add `api/index.py`, `vercel.json`, and same-origin `/api/v1/*` rewrites (when approved), configure env vars in Vercel Dashboard, register staging Google OAuth redirect URI, and verify live login + DB connectivity on staging.

---

## Vercel + Supabase Personal Staging Configuration (Implemented)
- **Scope:** Personal / non-commercial staging ONLY (`₹0` budget, Vercel Hobby + Supabase Free). Zero application business logic modified, zero migrations run, zero secrets committed, zero Git operations performed.
- **Exact Files Created:**
  - `api/index.py` (FastAPI ASGI entrypoint adding `backend/` to `sys.path` and exporting `app`)
  - `vercel.json` (monorepo Next.js build from `frontend/`, routes `/api/v1/:path*` → `/api/index.py` on the same domain, preserves `/auth/callback` on Next.js, sets `maxDuration: 60`, `memory: 1024`)
  - `requirements.txt` (root pointer `-r backend/requirements.txt` for Vercel Python builder)
  - `.python-version` (`3.12` for Vercel Python 3.12 runtime)
  - `backend/tests/test_vercel_entrypoint.py` (verifies `api/index.py`, `vercel.json`, `.python-version`, `requirements.txt`, and live `/api/v1/health/live` routing)
- **Required Vercel Environment Variables (names only — configure in Vercel Dashboard):**
  - Frontend: `NEXT_PUBLIC_API_BASE_URL=/api/v1`
  - Backend: `APP_ENV=staging`, `APP_DEBUG=false`, `DATABASE_URL` (Supabase Transaction Pooler port `6543` with `?sslmode=require`), `DB_POOL_MODE=null`, `DB_DISABLE_PREPARED_STATEMENTS=true`, `JWT_SECRET_KEY` (`>= 32` chars), `FRONTEND_URL=https://<your-vercel-domain>`, `CORS_ALLOWED_ORIGINS=https://<your-vercel-domain>`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI=https://<your-vercel-domain>/auth/callback`, `RATE_LIMIT_BACKEND=memory` *(demo only)*, `STORAGE_BACKEND=local` *(note: ephemeral)*, `MALWARE_SCAN_ENABLED=false` *(staging demo only; NEVER false in production)*
- **What Cannot Work on Vercel Hobby:**
  - Commercial/revenue-generating launch (prohibited by Vercel Hobby ToS).
  - Persistent `clamd` malware scanning daemon (TCP `3310`).
  - Uploads larger than Vercel's `4.5 MB` serverless body limit without direct-to-storage signed URLs.
  - Durable local filesystem uploads (`LocalStorageBackend` is ephemeral on serverless).
  - Automated DB backups/PITR and always-on availability (Supabase Free pauses after 7 days idle).
  - Multi-instance Redis distributed rate limiting / durable background jobs.

---

## Vercel Services Architecture Migration (Implemented)
- **Architecture:** Migrated `vercel.json` from the single-function `api/index.py` layout to the **current official Vercel Services schema** (`services` + `rewrites`, NOT legacy `experimentalServices`).
  - `frontend`: `root: "frontend/"`, `framework: "nextjs"`
  - `backend`: `root: "backend/"`, `framework: "fastapi"`, `entrypoint: "app.main:app"`
  - Rewrites: `/api/v1/:path*` → `{ "service": "backend" }`; `/(.*)` → `{ "service": "frontend" }` (preserves same-origin cookies, double-submit CSRF, and `/auth/callback` on Next.js).
- **Exact Files Created / Modified:**
  - `vercel.json` (migrated to `services` + `rewrites`)
  - `backend/.python-version` (new — pins Python `3.12` inside the `backend/` service)
  - `backend/tests/test_vercel_entrypoint.py` (updated to validate the new `services` schema, `backend/.python-version`, `backend/requirements.txt`, and `app.main:app` `/api/v1/health/live`)
  - `PROJECT_REVIEW.md` (cumulative update)
- **Dependencies:** Verified `python-dotenv 1.2.5` is already installed transitively via `pydantic-settings 2.16.4`. No `.env` modified, no migrations run, no secrets exposed, no Git operations performed.
- **Verification:** `ruff check tests\test_vercel_entrypoint.py` → `All checks passed!`; `pytest tests\test_vercel_entrypoint.py tests\test_supabase_db_compat.py -v` → **`7 passed, 1 warning in 0.24s`**.
- **Legacy note:** `api/index.py` and root `requirements.txt` remain unused on disk and can be removed manually whenever you clean up the repo (not deleted automatically to preserve existing code).

---

## Vercel Backend Packaging Fix (`setuptools` Flat-Layout Discovery)
- **Root cause:** `backend/pyproject.toml` used `setuptools` automatic package discovery. During Vercel's `uv sync --active --no-dev --locked --no-editable`, setuptools discovered both `app` and `alembic` at the top level and aborted wheel building with `Multiple top-level packages discovered in a flat-layout: ['app', 'alembic']`.
- **Exact packaging fix:** Added `[tool.setuptools.packages.find]` to `backend/pyproject.toml` (`where = ["."]`, `include = ["app*"]`, `exclude = ["alembic*", "tests*"]`). No Alembic files, `app.main:app` entrypoint, or application imports were modified.
- **Exact files changed:**
  - `backend/pyproject.toml`
  - `PROJECT_REVIEW.md` (cumulative update)
- **`uv.lock` status:** No `uv.lock` exists in the repository (`backend/uv.lock` and root `uv.lock` both absent). Note: `uv sync --locked` on Vercel only runs when a lockfile is present — if Vercel still generates/expects one, note that `backend/pyproject.toml` currently lists only the Phase 1 core dependencies (missing runtime deps present in `backend/requirements.txt`: `email-validator`, `argon2-cffi`, `PyJWT`, `google-auth`, `requests`, `httpx`, `python-multipart`, `boto3`, `redis`). Not changed here to keep the fix minimal.
- **Verification commands & actual results:**
  - `uv build --wheel --out-dir $env:TEMP\acadly_whl_check` (Python `3.12.15`) → exit `0`, built `acadly_backend-0.1.0-py3-none-any.whl` (`HAS_APP_MAIN=True`, `HAS_ALEMBIC=False`, `HAS_TESTS=False`)
  - `python -c "from app.main import app; print(app.title)"` → `APP_IMPORT_OK= Acadly API`
  - `alembic heads` → `0016_phase14_reviews_and_ratings (head)`
  - `ruff check .` → `All checks passed!`
  - `pytest -q` → **`98 passed, 13 skipped, 1 warning in 98.48s (0:01:38)`** (`13` live-infra tests skipped)
  - Frontend `npm run typecheck` → exit `0`; `npm run lint` → `✔ No ESLint warnings or errors`; `npm run build` → **`45/45` static pages**, exit `0`.
- **Remaining limitation:** `uv sync --active --no-dev --locked --no-editable` was **not** run because no `uv.lock` exists in the repo; wheel building was verified directly via `uv build --wheel` on Python `3.12`. No Git operations, `.env` edits, migrations, or deployments were performed.

---

## Vercel Backend Dependency Configuration Consistency Fix
- **Problem:** `backend/requirements.txt` declared `16` runtime dependencies, while `backend/pyproject.toml` declared only `7`. Vercel's `uv sync --active --no-dev --locked --no-editable` installs from `pyproject.toml`, risking missing runtime packages (`argon2-cffi`, `PyJWT`, `email-validator`, `google-auth`, `requests`, `httpx`, `python-multipart`, `boto3`, `redis`).
- **AST Import Audit:** Scanned all imports across `backend/app/` — third-party imports (`argon2`, `boto3`, `botocore`, `fastapi`, `google`, `httpx`, `jwt`, `pydantic`, `pydantic_settings`, `redis`, `sqlalchemy`, `starlette`) are 100% covered by the 16 runtime dependencies in `backend/requirements.txt` (zero missing packages).
- **Exact Changes:**
  - `backend/pyproject.toml`: Synced `[project].dependencies` with all `16` runtime dependencies from `backend/requirements.txt` using identical version constraints; kept `[project.optional-dependencies].dev` (`pytest`, `httpx`, `ruff`) and `[tool.setuptools.packages.find]` (`include = ["app*"]`, `exclude = ["alembic*", "tests*"]`) unchanged.
  - `PROJECT_REVIEW.md`: Cumulative update.
  - `uv.lock`: Not committed/kept (removed the temporary lockfile generated during local `uv sync` testing).
- **Verification Results:**
  - `uv build --wheel` (Python `3.12.15`): exit `0`, built `acadly_backend-0.1.0-py3-none-any.whl`
  - Clean Python `3.12.15` temp venv `uv sync --active --no-dev --no-editable`: exit `0`, resolved `61` / installed `52` packages
  - All 17 runtime imports + `from app.main import app`: **`CLEAN_ENV_ALL_IMPORTS_OK= Acadly API`** (exit `0`)
  - `alembic heads` (in clean venv): `0016_phase14_reviews_and_ratings (head)`
  - `ruff check .`: **`All checks passed!`**
  - `pytest -q`: **`98 passed, 13 skipped, 1 warning in 104.20s (0:01:44)`**
  - Frontend checks: Not run (zero frontend files modified).
- **Remaining limitation:** No `uv.lock` is checked in; if Vercel explicitly requires `--locked`, generate and commit `backend/uv.lock` via `uv lock` in a dedicated commit. No `.env` edits, migrations, Git operations, or deployments were performed.

---

## Vercel `backend/uv.lock` Generation & Locked Sync Verification
- **Files changed:**
  - `backend/uv.lock` (new — generated from `backend/pyproject.toml` with CPython `3.12.15`, `61` packages resolved)
  - `PROJECT_REVIEW.md` (cumulative update)
- **Verification commands & exact results:**
  - `uv lock --python 3.12` → exit `0` (`Resolved 61 packages in 709ms`)
  - `uv lock --check` → exit `0` (`Resolved 61 packages in 73ms`)
  - `uv sync --active --no-dev --link-mode hardlink --locked --no-editable` (clean temp Python `3.12.15` venv) → **exit `0`** (`Installed 52 packages in 3.38s`)
  - All 17 runtime imports + `from app.main import app` → **`CLEAN/LOCKED_ENV_ALL_IMPORTS_OK= Acadly API`**, exit `0`
  - `alembic heads` (inside locked clean venv) → `0016_phase14_reviews_and_ratings (head)`, exit `0`
  - `ruff check .` → **`All checks passed!`**
  - `pytest -q` → **`98 passed, 13 skipped, 1 warning in 97.51s (0:01:37)`**
- No application code, `.env`, secrets, database configuration, migrations, Git state, or deployments were modified.


---

## Vercel Services — Production Frontend API Base URL Fix

### Root Cause
In production on Vercel, the browser requested `http://localhost:8000/api/v1/auth/me` instead of `/api/v1/auth/me` because **both** `frontend/src/lib/env.ts` (line 7) and `frontend/src/lib/api/client.ts` (line 57) fell back to the hardcoded string `"http://localhost:8000/api/v1"` whenever `NEXT_PUBLIC_API_BASE_URL` was unset at build time.

### Investigation Findings
- Verified `/auth/me` calls the shared `apiRequest<UserSummary>("/auth/me", ...)` helper in `frontend/src/lib/api/auth.ts`.
- Recursive search across `frontend/src` confirmed the only remaining `localhost:8000` references are unit test mocks in `frontend/src/lib/api/client.test.ts` (lines 24, 29, 53, 68).

### Files Changed
- `frontend/src/lib/env.ts`: Added `defaultApiBaseUrl = process.env.NODE_ENV === "production" ? "/api/v1" : "http://localhost:8000/api/v1";` and wired `env.apiBaseUrl` to use it (Next.js dead-code-eliminates `http://localhost:8000` from production bundles while preserving local development defaults and `NEXT_PUBLIC_API_BASE_URL` override support).
- `frontend/src/lib/api/client.ts`: Imported `env` from `@/lib/env` and updated `baseUrl` to `(options.baseUrl ?? env.apiBaseUrl).replace(/\/+$/, "")`, removing the duplicate hardcoded fallback.
- `PROJECT_REVIEW.md`: Appended this remediation entry.

### Verification Results
All checks ran from `frontend/` and exited `0`:
- `npm run typecheck` (`tsc --noEmit`): passed (exit `0`).
- `npm run lint` (`next lint`): `✔ No ESLint warnings or errors`.
- `npm run test` (`vitest run`): `14 passed (14)` test files / `29 passed (29)` tests (`4.68s`).
- `npm run build` (`next build`): `45/45` static pages generated (exit `0`).
- Production bundle inspection (`.next/static/**/*.js`):
  - `ZERO_LOCALHOST_8000_IN_PRODUCTION_STATIC_BUNDLES`
  - `API_V1_LITERAL_MATCHES=4`

### Unchanged / Constraints Honored
- No API endpoint paths, authentication logic, CORS rules, or backend routing were modified.
- No secrets, `.env` files, database configuration, or migrations were modified.
- No Git operations or deployments were performed.
