# Assignment Wale — Staging Infrastructure Setup Guide (Staging Track Task 1)

> **Status:** Planning & pre-deployment setup guide. **No paid AWS resources have been provisioned, no `terraform apply` has been run, and `terraform`/`docker`/`aws` CLIs are not installed on this local machine.**

## 1. Architecture Overview (Target AWS Staging — `ap-south-1` Mumbai)

- **Frontend:** AWS Amplify Hosting (`infrastructure/amplify.yml`, `appRoot: frontend`) — runs `npm ci`, `npm run typecheck`, `npm run build` with `NEXT_PUBLIC_API_BASE_URL` pointing to the staging HTTPS API URL.
- **Backend Compute:** AWS ECS Fargate (`backend/Dockerfile`, multi-stage `python:3.12-slim`, non-root `appuser` UID `10001`, port `8000`).
- **Database:** Amazon RDS PostgreSQL `16` (private subnet, `publicly_accessible = false`, KMS CMK encrypted, `14`-day PITR).
- **Rate Limiting:** Amazon ElastiCache Redis `7.1` (private subnet, TLS + encryption at rest, single node in staging).
- **Object Storage:** Private Amazon S3 bucket (all 4 public-access blocks, `BucketOwnerEnforced`, versioning, KMS CMK, TLS-only policy, 7-day multipart / 90-day noncurrent lifecycle).
- **Malware Scanning:** Private ClamAV `clamd` ECS Fargate service (TCP `3310`, ingress strictly from ECS API security group, never public).
- **Secrets & Monitoring:** AWS Secrets Manager (CMK encrypted) + CloudWatch Logs (`/acadly/backend/staging`, 30-day retention).

## 2. Terraform Tooling & Validation Status

- **Local check:** `terraform`, `docker`, and `aws` CLI are **NOT installed** on this machine.
- **Official Terraform installation (Windows):**
  ```powershell
  winget install Hashicorp.Terraform
  # Verify >= 1.6.0
  terraform version
  ```
- **Pre-apply validation sequence (after installing Terraform & configuring remote encrypted S3 state):**
  ```powershell
  Set-Location infrastructure\terraform
  terraform fmt -check -recursive
  terraform init -backend=false
  terraform validate
  terraform providers
  terraform plan -var-file="staging.tfvars"
  ```
  *(Do NOT run `terraform apply` without explicit authorization and cost review.)*

## 3. Existing Terraform vs. Missing Components (Honest Gap List)

| Component | Present in `infrastructure/terraform/`? | Notes |
| --- | --- | --- |
| VPC, public/private subnets, IGW, public route table | **Yes** | `networking.tf` |
| Security Groups (`alb`, `ecs`, `rds`, `redis`, `clamav`) | **Yes** | `networking.tf` |
| RDS PostgreSQL 16 + KMS + backups | **Yes** | `rds_redis.tf` |
| ElastiCache Redis 7.1 (TLS + at-rest) | **Yes** | Missing Secrets Manager `auth_token` wiring |
| Private S3 bucket + lifecycle + TLS-only policy | **Yes** | `s3_kms.tf` |
| KMS CMK with rotation | **Yes** | `s3_kms.tf` |
| ECS Cluster + Task Definition + IAM roles + Log Group | **Yes** | Missing `secrets` block for `DATABASE_URL`/`JWT_SECRET_KEY`/`REDIS_URL` |
| **NAT Gateway / Private Route Table or VPC Endpoints** | **No (Missing)** | Required for private ECS egress |
| **ALB + ACM TLS Cert + HTTPS 443 Listener + Target Group** | **No (Missing)** | Target group should probe `/api/v1/health/ready` |
| **ECR Repository** | **No (Missing)** | Stores backend Docker images |
| **ECS Service (Backend) + ClamAV ECS Service/DNS** | **No (Missing)** | Required to actually run tasks & `clamd` |
| **CloudWatch Metric Alarms** | **No (Missing)** | Proposed in `docs/MONITORING_AND_OBSERVABILITY.md` |

## 4. Docker Validation Status

- **`backend/Dockerfile`:** Multi-stage `python:3.12-slim`, non-root `appuser` (UID `10001`), wheels installed cleanly, `HEALTHCHECK` on `/api/v1/health`, `uvicorn` on `0.0.0.0:8000`.
- **`backend/.dockerignore`:** Added in this task to prevent `.env`, `.venv/`, `storage_uploads/`, `tests/`, `scripts/`, and caches from entering the Docker build context.
- **Local `docker build`:** **BLOCKED** (`docker` CLI not installed locally).
- **Frontend:** Uses AWS Amplify Hosting (`infrastructure/amplify.yml`); `frontend/Dockerfile` is not required.

## 5. Required Staging Environment Variables & Secrets

- **Secrets Manager (never in code/tfvars/logs):** `DATABASE_URL` (with `?sslmode=require`), `JWT_SECRET_KEY` (`>= 32` chars), `REDIS_URL` (`rediss://...`), `SMTP_USERNAME`, `SMTP_PASSWORD`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`.
- **Non-secret ECS env:** `APP_ENV=staging`, `APP_DEBUG=false`, `AWS_REGION=ap-south-1`, `STORAGE_BACKEND=s3`, `AWS_S3_BUCKET`, `AWS_KMS_KEY_ID`, `RATE_LIMIT_BACKEND=redis`, `RATE_LIMIT_FAIL_CLOSED=true`, `MALWARE_SCAN_ENABLED=true`, `MALWARE_SCAN_HOST`, `MALWARE_SCAN_PORT=3310`, `FILE_ALLOW_UNSCANNED_DOWNLOADS=false`, `CORS_ALLOWED_ORIGINS=https://<staging-frontend-domain>`.
- **Amplify env:** `NEXT_PUBLIC_API_BASE_URL=https://<staging-api-domain>/api/v1`.

## 6. Estimated Monthly AWS Staging Cost (Single-AZ Estimates — NOT Actual Billing)

| Service | Sizing Assumption (`ap-south-1`) | Est. Monthly USD |
| --- | --- | ---: |
| RDS PostgreSQL 16 | `db.t4g.small` single-AZ, 50 GB gp3 | ~$28–35 |
| ElastiCache Redis 7.1 | `cache.t4g.micro` single node | ~$14–18 |
| ECS Fargate (Backend) | 1 task, 0.5 vCPU / 1 GB RAM | ~$18–22 |
| ECS Fargate (ClamAV) | 1 task, 1 vCPU / 2–3 GB RAM | ~$38–52 |
| Application Load Balancer | 1 ALB, low staging traffic | ~$20–25 |
| NAT Gateway (1 AZ) *or* VPC Endpoints | 1 NAT GW + low data | ~$35–45 |
| S3 + KMS + CloudWatch Logs | Low staging volume, 1 CMK | ~$5–12 |
| Amplify Hosting | Low staging traffic | ~$0–5 |
| **Estimated Staging Total** | *Excludes taxes, Route53, SES, & spikes* | **~$158–214 / mo** |

*(Actual AWS billing depends on exact region, uptime hours, data transfer, and Free Tier eligibility. Tear down or scale staging tasks to 0 when idle to reduce cost.)*

## 7. Required AWS Credentials / Permissions & Pre-Deployment Steps

1. Install Terraform `>= 1.6.0`, AWS CLI v2, and Docker locally (or run inside CI).
2. Authenticate via AWS IAM Identity Center / SSO (never commit long-lived `AKIA*` keys).
3. Create an encrypted S3 bucket for Terraform remote state + populate `staging.tfvars` (untracked).
4. Add missing Terraform resources (NAT/VPCE, ECR, ALB+ACM, Backend & ClamAV ECS services, Secrets Manager `secrets` block, CloudWatch alarms).
5. Run `terraform fmt`, `init`, `validate`, `plan`, review cost, and obtain explicit approval before `terraform apply`.
6. Run Alembic migrations (`0001`→`0016`) and all 13 live integration tests (`TEST_POSTGRES_URL`, `TEST_REDIS_URL`, `TEST_S3_BUCKET`, `TEST_CLAMAV_HOST`).
