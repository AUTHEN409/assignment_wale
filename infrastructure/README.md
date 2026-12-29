# Infrastructure Preparation (AWS)

This directory contains **non-production templates and preparation notes** for the approved AWS architecture. No resources are provisioned or deployed in Phase 1.

## Approved Target Services

| Service | Purpose | Phase 1 Artifact |
| --- | --- | --- |
| **AWS Amplify Hosting** | Host the Next.js (`frontend/`) web app | `infrastructure/amplify.yml` |
| **AWS ECS with Fargate** | Run containerized FastAPI (`backend/`) service | `backend/Dockerfile`, `infrastructure/ecs-task-definition.example.json` |
| **AWS S3** | Private object storage for future academic deliverables | Placeholder env vars only (`AWS_S3_BUCKET`) |
| **AWS KMS** | Encryption key management for S3 & Secrets Manager | Placeholder env vars only (`AWS_KMS_KEY_ID`) |
| **AWS Secrets Manager** | Runtime injection of `DATABASE_URL` and future secrets | Referenced as placeholders in ECS task template |
| **AWS CloudWatch** | Structured JSON logs from FastAPI (`JsonLogFormatter`) | Log group placeholder (`CLOUDWATCH_LOG_GROUP`) |
| **PostgreSQL (Single DB)** | Primary relational database (managed RDS in cloud) | Lazy SQLAlchemy engine + Alembic scaffold in `backend/` |

## Security Rules

- Never commit AWS access keys, account IDs, ARNs with real credentials, or `.env` files.
- Use IAM task execution roles (least privilege) for ECS Fargate instead of static IAM keys.
- Inject secrets at runtime from AWS Secrets Manager into ECS container definitions.
