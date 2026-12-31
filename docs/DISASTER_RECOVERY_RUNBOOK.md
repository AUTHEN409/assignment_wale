# Assignment Wale — Disaster Recovery Runbook (Phase 15 Task 7)

> **Important:** All RTO/RPO targets below are **proposed initial objectives** — none are proven until a live staging restore drill is completed. Never restore over a live production database directly.

## 1. Proposed RTO / RPO Targets (Untested)

| Component | Proposed RPO | Proposed RTO | Source of Truth |
| --- | --- | --- | --- |
| **PostgreSQL (RDS 16)** | `<= 5 min` (PITR) | `<= 30 min` | RDS automated backups (`14`-day retention, KMS encrypted) |
| **Application Compute (ECS Fargate)** | `0` (stateless) | `<= 10 min` | ECR image + Terraform task definition |
| **Redis (ElastiCache 7.1)** | Ephemeral (rate limits only) | `<= 15 min` | Non-authoritative; safe to start empty |
| **S3 Private Uploads** | `~0` (versioned) | `<= 15 min` | S3 Versioning (`90`-day noncurrent retention, KMS CMK) |

## 2. PostgreSQL Restore Procedure (9 Steps)

1. **Identify the failure** (corrupt data, accidental deletion, failed migration, or AZ/region loss) and declare incident severity.
2. **Select a recovery point** (latest healthy PITR timestamp or pre-migration manual snapshot before the incident).
3. **Restore into an isolated environment** (new RDS instance name, private DB subnet group, restricted SG, KMS encryption enabled — **never overwrite production in place**).
4. **Verify schema & Alembic revision:** Run `alembic current` against the restored DB and confirm expected head (`0016_phase14_reviews_and_ratings`).
5. **Verify critical business tables:** Confirm non-zero / expected row counts for `users`, `vendor_profiles`, `orders`, `payments`, `journal_entries`, `ledger_lines`, and `order_reviews`.
6. **Validate ledger consistency:** Verify `SUM(DEBIT) == SUM(CREDIT)` for every `journal_entry_id` in `ledger_lines`, and confirm no negative `WRITER_PAYABLE:*` balances exist.
7. **Validate order & payment records:** Confirm `payments.status = 'SUCCEEDED'` matches `orders.payment_status = 'SUCCEEDED'` with zero duplicate active orders per `accepted_quotation_id`.
8. **Perform application smoke tests:** Point a staging API task at the restored DB; verify `/api/v1/health/ready`, login, writer listing, order detail, and admin finance analytics.
9. **Document recovery approval:** Record incident owner, exact recovery timestamp, verification outputs, and cutover sign-off before updating Secrets Manager `DATABASE_URL`.

## 3. Redis Recovery

- Redis holds **only** distributed sliding-window rate-limit counters — zero financial or authoritative user state.
- On restart or failover, rate-limit windows reset cleanly without data loss. Ensure TLS (`rediss://`), AUTH, and private VPC SG rules remain active before marking service ready.

## 4. S3 Object Recovery

- Versioning is enabled (`aws_s3_bucket_versioning.uploads`).
- For accidental deletes: list object versions in the private bucket, verify the prior version ID (not the delete marker), and restore/copy or remove the delete marker using an authorized admin IAM session.
- Incomplete multipart uploads abort automatically after `7` days; noncurrent versions expire after `90` days. Never make the bucket public during recovery.

## 5. Local Verification Performed vs. Pending Staging Drills

- **Tested locally:** `/health/live`, `/health/ready` (`503` on DB/Redis outage with zero secret leaks), bounded metrics & `ADMIN`-only protection (`test_phase15_observability.py`), `get_db()` explicit rollback, Redis reconnect/fail-closed mocked tests, and S3 error-handling mocked tests.
- **Pending in staging:** Full RDS PITR restore drill, live Redis failover drill, live S3 version restore drill, and ClamAV task restart test.
