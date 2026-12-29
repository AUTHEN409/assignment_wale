# Environment Variables Reference

All configuration is environment-driven. **Never commit real `.env` files, API keys, or production credentials.**

## Frontend (`frontend/.env.local`)

Only `NEXT_PUBLIC_*` variables are exposed to the browser. Never place secrets here.

| Variable | Example | Description |
| --- | --- | --- |
| `NEXT_PUBLIC_APP_NAME` | `Acadly` | Display brand name placeholder |
| `NEXT_PUBLIC_APP_URL` | `http://localhost:3000` | Public URL of the frontend |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000/api/v1` | FastAPI v1 base URL used by the centralized API client |

## Backend (`backend/.env`)

Server-side only. Never exposed to the frontend bundle.

| Variable | Default | Description |
| --- | --- | --- |
| `APP_NAME` | `Acadly API` | Public service name returned in OpenAPI & health |
| `APP_ENV` | `development` | One of `development`, `staging`, `production`, `test` |
| `APP_DEBUG` | `false` | FastAPI debug flag (keep `false` outside local debugging) |
| `APP_VERSION` | `0.1.0` | Semantic API version |
| `API_V1_PREFIX` | `/api/v1` | Prefix for v1 routes |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated explicit origins (`*` rejected in production) |
| `DATABASE_URL` | *(empty)* | PostgreSQL SQLAlchemy URL (`postgresql+psycopg://...`) |
| `DB_ECHO` | `false` | Log SQL statements (development only) |
| `DB_POOL_SIZE` | `5` | SQLAlchemy connection pool size |
| `DB_MAX_OVERFLOW` | `10` | Max overflow connections beyond pool size |
| `AWS_REGION` | `us-east-1` | Target AWS region placeholder |
| `AWS_S3_BUCKET` | *(empty)* | Future private S3 bucket name |
| `AWS_KMS_KEY_ID` | *(empty)* | Future KMS key alias/ID |
| `AWS_SECRETS_MANAGER_SECRET_NAME` | *(empty)* | Future Secrets Manager secret name |
| `CLOUDWATCH_LOG_GROUP` | `/acadly/backend/dev` | Target CloudWatch log group label |
