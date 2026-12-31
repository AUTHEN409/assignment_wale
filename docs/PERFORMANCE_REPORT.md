# Assignment Wale — Performance & Load Testing Report (Phase 15 Task 6)

> **Environment Disclaimer:** All measurements below were collected on a **local developer machine** (`8` CPUs, `7.8 GB` RAM / `1.2 GB` free) using an **isolated temporary SQLite database** (`20` writers, `10` clients, `40` completed orders, `40` payments, `20` reviews, immutable double-entry ledger entries) and FastAPI `TestClient`. **External tools (`k6`, `locust`, `wrk`, `ab`), live PostgreSQL (`EXPLAIN ANALYZE`), Redis, S3, and ClamAV were not available locally.** Staging load testing against PostgreSQL/RDS remains required prior to production launch.

## 1. Baseline vs. Post-Optimization Endpoint Measurements

| Endpoint | Baseline Queries | After Queries | Baseline P50 / P95 / P99 (ms) | After P50 / P95 / P99 (ms) | Error Rate |
| --- | ---: | ---: | --- | --- | ---: |
| `GET /api/v1/health` | `0` | `0` | 3.24 / 4.08 / 4.17 | 8.26 / 10.11 / 10.58 | 0% |
| `GET /api/v1/writers` (`page_size=20`) | `8` | `8` | 13.32 / 14.12 / 14.48 | 14.59 / 17.18 / 22.99 | 0% |
| `GET /api/v1/writers/{id}` | `8` | `8` | 9.94 / 10.81 / 10.98 | 11.97 / 21.09 / 29.94 | 0% |
| `GET /api/v1/writers/{id}/reviews` | `4` | `4` | 7.02 / 8.28 / 8.46 | 7.95 / 9.01 / 10.14 | 0% |
| `GET /api/v1/client/orders` | `18` | `18` | 14.00 / 14.83 / 15.67 | 17.11 / 23.34 / 24.07 | 0% |
| `GET /api/v1/admin/overview` | `17` | `17` | 27.57 / 48.36 / 68.19 | 17.35 / 20.94 / 23.96 | 0% |
| **`GET /api/v1/analytics/admin/finance`** | **`54` (`2×N` N+1)** | **`14` (O(1))** | **34.58 / 81.19 / 92.18** | **23.66 / 30.44 / 31.87** | **0%** |

## 2. Confirmed Bottleneck & Fix Implemented

- **Issue:** `get_admin_finance_analytics()` (`backend/app/services/analytics.py`) loaded all `WRITER_PAYABLE:%` `LedgerAccount` rows and called `get_account_balance()` in a Python loop — **2 SQL queries per writer** (`54` total queries for 20 writers; would exceed `2,000` queries at 1,000 writers).
- **Fix:** Replaced the loop with a single aggregate `GROUP BY LedgerLine.direction` query across `WRITER_PAYABLE:%` accounts, keeping exact `Decimal` / `q2()` arithmetic and `CREDIT - DEBIT` accounting semantics.
- **Measured Impact:** Queries dropped **54 → 14 (−74.1%)**, P95 dropped **81.19 ms → 30.44 ms (−62.5%)**, P99 dropped **92.18 ms → 31.87 ms (−65.4%)**.

## 3. Controlled Concurrency Sweep (`GET /api/v1/writers?page=1&page_size=20`)

| Virtual Users | Total Requests | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Errors |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 20 | 5.5 | 166.14 | 281.09 | 284.75 | 0 |
| 5 | 30 | 4.9 | 900.98 | 1721.18 | 1831.14 | 0 |
| 10 | 40 | 5.9 | 1705.41 | 2763.27 | 2935.57 | 0 |
| 25 | 50 | 5.8 | 4070.34 | 6063.42 | 6223.78 | 0 |

*Note:* The concurrency sweep instantiated a fresh `TestClient(app)` per request (measuring full FastAPI lifespan + SQLite file locking serialization), which dominates latency and caps throughput at ~5–6 RPS locally. Multi-worker Uvicorn/Gunicorn on ECS Fargate + PostgreSQL + Redis must be benchmarked with `k6` or `locust` in staging to determine true production RPS.

## 4. Frontend Build & Bundle Sizes (`next build`, Next.js 15.5.31)

- Shared First Load JS across all routes: **`103 kB`**
- Public landing page (`/`): **`999 B`** route chunk (**`124 kB`** First Load JS)
- Writer discovery (`/writers`): **`11.6 kB`** (**`134 kB`** First Load JS)
- Largest authenticated route (`/client/orders/[order_id]`): **`9.96 kB`** (**`190 kB`** First Load JS)
- All `45/45` static pages generated cleanly with zero bundle bloat.
- Live Core Web Vitals (LCP/CLS/INP) require browser profiling against the deployed staging CDN/Amplify environment.

## 5. Repeatable Regression Test

- Added `backend/tests/test_phase15_performance.py`: asserts bounded O(1) SQL query counts for `/writers` (`<= 12` queries), `/analytics/admin/finance` (`<= 20` queries across 15 writers), exact `Decimal` payable total (`2700.00`), and `page_size=200` rejection (`422`).
- Run benchmark anytime: `Set-Location backend; .\.venv\Scripts\python.exe scripts\perf_benchmark.py`.

## 6. Remaining Limitations & Staging Recommendations

- Run `k6` / `locust` against isolated staging (ECS Fargate + RDS PostgreSQL 16 + ElastiCache Redis + S3 + ClamAV) for 10, 25, 50, and 100 concurrent users.
- Capture PostgreSQL `EXPLAIN ANALYZE` on `orders`, `quotations`, `ledger_lines`, `journal_entries`, and `order_reviews` once dataset exceeds 10k rows.
- Consider bulk/cached read-only dashboard summaries only if measured staging PostgreSQL CPU/latency exceeds SLA — never cache mutable financial balances without an explicit invalidation design.
