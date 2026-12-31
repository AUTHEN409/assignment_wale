# Deployment Architecture (AWS)

- **Frontend (`frontend/`):** Deployed separately via **AWS Amplify Hosting** (`infrastructure/amplify.yml`). No AWS backend credentials are ever exposed in Next.js bundles.
- **Backend (`backend/`):** Containerized FastAPI running on **AWS ECS Fargate** inside private subnets behind an HTTPS ALB (`infrastructure/terraform/ecs_iam.tf`).
- **Database:** **Amazon RDS PostgreSQL 16** (single primary database, private subnet group, KMS encryption at rest, Multi-AZ and deletion protection in production, port `5432` restricted to ECS SG only).
- **Rate Limiting:** **Amazon ElastiCache Redis 7.1** (encryption at rest + in transit, port `6379` restricted to ECS SG only, fail-closed `503` default).
- **File Storage:** Private **Amazon S3** bucket with `block_public_*`, versioning, KMS CMK encryption with annual rotation, TLS-only bucket policy, and IAM task-role access (`s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` scoped to bucket objects only).
- **Malware Scanning:** ClamAV (`clamd`) sidecar or private ECS service reachable via `MALWARE_SCAN_HOST:3310`.
- **Secrets & Logs:** **AWS Secrets Manager** injected via ECS execution role (`DATABASE_URL`, `JWT_SECRET_KEY`, `SMTP_*`, `GOOGLE_CLIENT_SECRET`, `REDIS_URL`); structured JSON logs sent to **CloudWatch Logs** (`90`-day retention in production).
