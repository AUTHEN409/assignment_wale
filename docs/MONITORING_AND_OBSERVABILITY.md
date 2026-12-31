# Assignment Wale — Monitoring & Observability Guide (Phase 15 Task 7)

> **Status:** Application-level health probes, structured JSON logging, and bounded-cardinality admin metrics are **implemented**. AWS CloudWatch alarms and paging integrations below are **proposed designs (not yet provisioned)**.

## 1. Health & Readiness Endpoints

| Endpoint | Purpose | External Deps | Failure Status |
| --- | --- | --- | --- |
| `GET /api/v1/health` | Basic availability & DB config flag (backward compatible) | None | `200` |
| `GET /api/v1/health/live` | Container orchestrator **liveness** probe | None (pure process) | Always `200` |
| `GET /api/v1/health/ready` | Container/ALB **readiness** probe | DB `SELECT 1`, Redis `PING` (if `rate_limit_backend=redis`), Storage config, Scanner config | `503` if DB or fail-closed Redis is unavailable |

- Zero secrets, connection strings, internal IPs, or raw stack traces are ever returned.

## 2. Structured Logging

- Emits single-line JSON via `backend/app/core/logging.py` with `timestamp`, `level`, `logger`, `message`, `request_id` (sanitized allowlist `^[A-Za-z0-9._-]{1,64}$`), `method`, `path`, `status_code`, `duration_ms`, and `event`.
- Never logs passwords, JWTs, refresh tokens, API keys, `DATABASE_URL`, `REDIS_URL`, AWS credentials, or payment document contents.

## 3. Application Metrics (ADMIN-Only)

- Endpoint: `GET /api/v1/admin/metrics` (**strictly `ADMIN`-authenticated**, never public).
- Tracks: `uptime_seconds`, `http_requests_total`, `http_status_classes` (`2xx`/`3xx`/`4xx`/`5xx`), `http_errors_4xx`, `http_errors_5xx`, `rate_limit_rejections_429`, `http_duration_ms_avg`, `http_duration_ms_max`, and `http_requests_by_route`.
- **Bounded cardinality:** Uses matched FastAPI route templates (or `unmatched` / `other`, capped at `120` route labels). Never uses user IDs, order IDs, emails, or raw paths.

## 4. Proposed CloudWatch Alarms (Not Yet Provisioned)

| Alarm | Severity | Suggested Threshold |
| --- | --- | --- |
| API 5xx error rate | Critical | `> 2%` over 5 min |
| API p95 latency | Warning | `> 1,000 ms` over 5 min |
| ECS running task count < desired | Critical | `>= 1` min |
| ECS CPU / Memory | Warning | `> 80%` over 10 min |
| RDS CPU / Free storage | Critical | CPU `> 85%` or storage `< 10 GB` |
| RDS connections | Warning | `> 80%` of `max_connections` |
| ElastiCache memory / evictions | Warning | Memory `> 80%` or evictions `> 0` |
| S3 5xx / AccessDenied spike | Critical | `> 5` errors in 5 min |
| ClamAV unreachable (`upload_blocked_scan_failed`) | Critical | `> 3` events in 5 min |
| RDS automated backup failure | Critical | Any failure event |

## 5. Incident Response Summary

- **Database unavailable:** Verify RDS status, SG rules (`5432` from ECS SG only), Secrets Manager rotation, and `/health/ready`. Escalate to P1 if outage `> 5 min`.
- **Redis unavailable:** App fails closed (`503`) by default to preserve rate limits. Verify ElastiCache node health & TLS/AUTH; never disable rate limiting in production without explicit incident approval.
- **ClamAV unavailable:** Protected uploads fail closed (`503`); existing non-upload routes stay healthy. Restart `clamd` task and verify `freshclam` signatures.
- **S3 unavailable:** Check AWS S3 health, task IAM permissions, KMS key status, and VPC egress.
- **Auth/5xx spike:** Inspect CloudWatch logs by `request_id` and `event` (`login_failed`, `rate_limit`, `s3_put_failed`).
