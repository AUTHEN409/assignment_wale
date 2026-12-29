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
