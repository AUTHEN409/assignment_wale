# Acadly — Youth-Focused Academic Services Marketplace

> **Current Stage:** Phase 5 — Pricing & Quotation Engine
> Payment gateway, payouts, full order management, chat, file delivery, Notes Marketplace, and reviews belong to Phase 6+ and are **not implemented yet**.

## Monorepo Structure

```text
.
├── frontend/          # Next.js 15 (App Router), React 19, TypeScript (strict), Tailwind, shadcn/ui
├── backend/           # Python, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, Argon2id, PyJWT, google-auth
├── infrastructure/    # AWS Amplify, ECS Fargate, S3/KMS/Secrets Manager/CloudWatch templates
├── docs/              # Development, auth architecture, DB schema, env vars, security docs
├── scripts/           # Local dev and verification scripts (PowerShell)
├── .github/           # GitHub Actions CI, PR template, issue template
├── .env.example       # Shared environment variable reference
├── .gitignore
├── PROJECT_REVIEW.md  # Cumulative phase review log
└── README.md
```

## Quick Start

### 1. Environment Setup

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local
```

### 2. Run Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- API docs (non-production): `http://127.0.0.1:8000/docs`

### 3. Run Frontend (Next.js)

```powershell
cd frontend
npm install
npm run dev
```

- Public & Auth Routes: `/`, `/login`, `/register`, `/forgot-password`, `/reset-password`, `/verify-email`, `/auth/callback`
- Role-Protected Portals: `/client`, `/vendor`, `/admin`

## Documentation

- [Pricing Architecture](docs/PRICING_ARCHITECTURE.md)
- [Marketplace Architecture](docs/MARKETPLACE_ARCHITECTURE.md)
- [Profile Architecture](docs/PROFILE_ARCHITECTURE.md)
- [REST API Documentation](docs/API_DOCUMENTATION.md)
- [Authentication Architecture](docs/AUTHENTICATION_ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Development Guide](docs/DEVELOPMENT_GUIDE.md)
- [Environment Variables](docs/ENVIRONMENT_VARIABLES.md)
- [Security Baseline](docs/SECURITY.md)
- [Cumulative Project Review](PROJECT_REVIEW.md)
- [AWS Infrastructure Prep](infrastructure/README.md)


## Phase 6 — Order Management System

- Automatic, idempotent order creation upon accepting a valid quotation (`0005_phase6_orders`).
- Centralized order lifecycle state machine with immutable status history and deadline change approvals.
- Client (`/client/orders`), Vendor (`/vendor/orders`), and Admin (`/admin/orders`) dashboards.
- Physical material pickup/delivery coordination with role-gated address visibility and proof reference fields.
- Cancellation requests, dispute resolution, and strictly admin-only internal notes.
- Communication reference hooks (`conversation_reference_id`) prepared for Phase 7 chat (no chat or payments implemented in Phase 6).
- See [docs/ORDER_MANAGEMENT_ARCHITECTURE.md](docs/ORDER_MANAGEMENT_ARCHITECTURE.md) and [PROJECT_REVIEW.md](PROJECT_REVIEW.md) for full details.


## Phase 7 — Secure Chat & File Management

- Order-linked messaging across `CLIENT_VENDOR_ADMIN_GROUP`, `ADMIN_CLIENT`, and `ADMIN_VENDOR` channels (`0006_phase7_chat_files`).
- Authenticated REST polling fallback (15s interval, pauses when tab hidden), immutable message history, controlled admin moderation, conversation locking, and read/unread tracking.
- Private file uploads extending Phase 3 `StorageBackend` with extension/MIME/magic-byte validation, UUID keys, duplicate filename versioning, SHA-256 checksums, and safe `Content-Disposition: attachment` downloads.
- Honest malware scanning hook (`PENDING_SCAN` when unconfigured; ClamAV socket client ready for production).
- See [docs/CHAT_ARCHITECTURE.md](docs/CHAT_ARCHITECTURE.md), [docs/FILE_MANAGEMENT_ARCHITECTURE.md](docs/FILE_MANAGEMENT_ARCHITECTURE.md), and [PROJECT_REVIEW.md](PROJECT_REVIEW.md).


## Phase 8 (Revised) — Manual Payments, Indore Operations & Nearby Discovery

- **Manual Payments (No Online Gateways):** Admin-configurable UPI/bank/cash instructions, client submissions + private receipt proof, and admin-only verification (`SUBMITTED` → `UNDER_REVIEW` → `SUCCEEDED` / `REJECTED`).
- **Indore-Only Service Area:** Configurable `service_areas` seeded with Indore, Madhya Pradesh, India (`pin_prefix="452"`), backend validation, and audited exceptions.
- **Nearby Writer Discovery:** Opt-in browser geolocation + manual area/PIN fallback, transient coordinates, Haversine `5 → 10 → 15 km` expansion inside Indore, and capacity-first ranking.
- See [docs/PAYMENT_ARCHITECTURE.md](docs/PAYMENT_ARCHITECTURE.md), [docs/LOCATION_DISCOVERY_ARCHITECTURE.md](docs/LOCATION_DISCOVERY_ARCHITECTURE.md), and [PROJECT_REVIEW.md](PROJECT_REVIEW.md).


## Phase 8 Integration Correction — Quotation Service Location → Order

- Clients must submit a validated Indore service location (`service_address`, `service_city`, `service_state`, `service_pin_code`, optional landmark/GPS) when creating a quotation request (`0010_phase8_quotation_service_location`).
- Acceptance revalidates the stored location against active service areas and atomically copies all 8 location snapshot fields onto the created `Order`.
