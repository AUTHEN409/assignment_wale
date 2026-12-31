# Disaster Recovery & Backup Runbook

> **Status:** Procedures documented and encoded in Terraform (`infrastructure/terraform/rds_redis.tf`). **No live restore drill has been executed yet** (requires provisioned AWS RDS).

## Recovery Objectives (Proposed Targets)
- **RPO (Recovery Point Objective):** `<= 5 minutes` (via RDS automated backups + transaction logs for PITR)
- **RTO (Recovery Time Objective):** `<= 60 minutes` (new RDS instance restore + ECS task secret update + health check)

## Automated Backup Configuration
- RDS PostgreSQL 16 `backup_retention_period = 14` days (enables Point-In-Time Recovery).
- Daily backup window: `20:00-21:00 UTC`.
- `deletion_protection = true` and final snapshot enabled in `production`.
- S3 bucket versioning enabled on private uploads bucket to recover overwritten/deleted objects.

## Restore Procedure (PostgreSQL RDS)
1. Identify the target restore timestamp (UTC) or manual snapshot in AWS RDS Console.
2. Restore to a **new** RDS instance (never overwrite the live primary directly) in the same private DB subnet group and security group.
3. Verify `alembic current` matches the deployed application revision (`0013_phase10_notifications`).
4. Run financial reconciliation query verifying `SUM(DEBIT) == SUM(CREDIT)` across `ledger_lines` and zero negative `WRITER_PAYABLE` balances.
5. Update `DATABASE_URL` in AWS Secrets Manager and force a new ECS Fargate deployment.
6. Verify `GET /api/v1/health` returns `200`, test login, order read, and `/admin/finance/summary`.
7. Record drill timestamp, actual RTO, and sign-off in `PROJECT_REVIEW.md`.
