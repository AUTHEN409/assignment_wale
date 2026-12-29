# Development Guide

## Prerequisites

- **Node.js** 20+ (tested on Node 24) and **npm**
- **Python** 3.11+ (tested on Python 3.14) and **pip**
- **PostgreSQL** 15+ (optional in Phase 1; required starting Phase 2)
- **Git**

## Running Locally

You can start each app manually or use the helper scripts in `scripts/`:

```powershell
.\scripts\dev-backend.ps1
.\scripts\dev-frontend.ps1
```

## Quality Checks

### Frontend (`frontend/`)

```powershell
npm run typecheck      # Strict TypeScript check (tsc --noEmit)
npm run lint           # ESLint (next/core-web-vitals + typescript)
npm run format:check   # Prettier check
npm run test           # Vitest unit tests
npm run build          # Next.js production build
```

### Backend (`backend/`)

```powershell
python -m compileall -q app
pytest                 # Unit & API tests (health, config, security, error envelopes)
ruff check app tests   # Optional lint check (included in requirements-dev.txt)
```

### All-in-One

```powershell
.\scripts\verify-all.ps1
```

## Architecture Conventions

- **Design System Reuse:** Import UI primitives from `@/components/ui/*` and shared layouts from `@/components/layouts/*`. Do not duplicate card/nav/button markup across portals.
- **API Client:** Always call the backend through `src/lib/api/client.ts` so timeouts, network errors, and backend error envelopes are normalized consistently.
- **Backend Versioning:** Register new FastAPI endpoint routers under `app/api/v1/router.py`.
- **Database Migrations:** Once Phase 2 models are added to `app/db/base.py`, generate Alembic revisions via `alembic revision --autogenerate -m "..."`.

## Git Conventions

- Branch naming: `feat/<scope>`, `fix/<scope>`, `chore/<scope>`, `docs/<scope>`
- Commit format: Conventional Commits (e.g., `chore(phase-1): scaffold monorepo foundation and design system`)
