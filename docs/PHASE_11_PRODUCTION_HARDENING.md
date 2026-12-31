# Phase 11 — Production Hardening & Infrastructure

## Six-Area Implementation Status

| Area | Status | Notes |
| --- | --- | --- |
| 1. PostgreSQL Compatibility & Concurrency | **PARTIAL / EXTERNALLY BLOCKED** | Alembic chain audited (`0001`→`0013` single linear head). Migration `0007` uses `op.create_unique_constraint` (PostgreSQL-compatible; blocks from-scratch SQLite Alembic runs). Real PostgreSQL integration test suite added (`backend/tests/test_phase11_postgres_integration.py`) gated by `TEST_POSTGRES_URL`. **BLOCKED locally:** `psql` / `docker` not installed. |
| 2. AWS S3 Storage Adapter | **IMPLEMENTED (unit tested)** | `S3StorageBackend` added to `backend/app/services/storage.py` with private KMS/AES256 encryption, traversal checks, lazy `boto3` import, and presigned download URL generation. Local backend preserved. Live S3 bucket test **BLOCKED** (no AWS credentials). |
| 3. Redis Distributed Rate Limiting | **IMPLEMENTED (unit tested)** | `RedisSlidingWindowRateLimiter` added to `backend/app/core/rate_limit.py` using atomic sorted-set pipelines, fail-closed `503` default, and optional fail-open memory fallback. Wired into `create_app()`. Live Redis test **BLOCKED** (no `redis-server` / `docker`). |
| 4. ClamAV File Security | **IMPLEMENTED (unit tested)** | `chat.py` now blocks `INFECTED` uploads with HTTP `422` **before** calling `storage.save()`, recording an audit event. Configurable `MALWARE_SCAN_TIMEOUT_SECONDS` added. Unconfigured scanner stays `PENDING_SCAN` (never treated as clean). Live `clamd` test **BLOCKED** (no `clamd` / `docker`). |
| 5. AWS Terraform IaC | **IMPLEMENTED (static)** | Modular Terraform under `infrastructure/terraform/` (VPC, SGs, RDS PostgreSQL 16, ElastiCache Redis 7.1, private S3 + KMS CMK rotation, ECS Fargate + least-privilege IAM + CloudWatch). Frontend stays separate in `infrastructure/amplify.yml`. **`terraform validate` BLOCKED** (`terraform` CLI not installed locally). |
| 6. Backup & Recovery Runbook | **DOCUMENTED** | Automated RDS backups (`14`-day retention, PITR, Multi-AZ + deletion protection in production) configured in `rds_redis.tf`; restore procedures and validation checklist documented in `docs/DISASTER_RECOVERY.md`. Restore test **BLOCKED** (requires live RDS). |

## New Dependencies (`backend/requirements.txt`)
- `boto3>=1.35.0,<2.0.0` (AWS S3 adapter; lazily imported)
- `redis>=5.2.0,<6.0.0` (Redis distributed rate limiter; lazily imported)

## New Environment Variables
- `AWS_S3_PRESIGNED_URL_EXPIRE_SECONDS` (default `300`)
- `RATE_LIMIT_BACKEND` (`memory` | `redis`, default `memory`)
- `REDIS_URL` (required when `RATE_LIMIT_BACKEND=redis`)
- `REDIS_KEY_PREFIX` (default `acadly:rl`)
- `RATE_LIMIT_FAIL_CLOSED` (default `true`)
- `MALWARE_SCAN_TIMEOUT_SECONDS` (default `10.0`)
- `TEST_POSTGRES_URL` (optional; enables `test_phase11_postgres_integration.py`)


---

## Phase 11 Security Correction — Centralized Malware Scanning for All Uploads

- Added shared `scan_upload_or_reject()` in `backend/app/services/malware_scanner.py`.
- Hardened `ClamAVSocketScanner._read_full_response()` to read fragmented TCP responses until NUL/newline terminator with a bounded buffer (`64 KB`) and timeout; incomplete, empty, or malformed responses always classify as `SCAN_FAILED` (never `CLEAN`).
- Integrated `scan_upload_or_reject()` **after validation and before `storage.save()`** across all 5 upload endpoints:
  1. `backend/app/api/v1/endpoints/chat.py`
  2. `backend/app/api/v1/endpoints/client_profile.py`
  3. `backend/app/api/v1/endpoints/vendor_profile.py`
  4. `backend/app/api/v1/endpoints/media.py`
  5. `backend/app/api/v1/endpoints/manual_payments.py`
- Policy: `CLEAN` → allowed; `INFECTED` → HTTP `422`; `SCAN_FAILED` → HTTP `503`; `PENDING_SCAN` → allowed only in non-production with `MALWARE_SCAN_ENABLED=false` (rejected with `503` in production or when scanning is enabled).
