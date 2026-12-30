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
| `APP_NAME` | `Acadly API` | Public service name |
| `APP_ENV` | `development` | `development`, `staging`, `production`, or `test` |
| `APP_DEBUG` | `false` | FastAPI debug flag (keep `false` in prod) |
| `APP_VERSION` | `0.2.0` | Semantic API version |
| `API_V1_PREFIX` | `/api/v1` | Prefix for v1 routes |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` |
| `FRONTEND_URL` | `http://localhost:3000` | Used for email verification and password reset links |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Explicit origins (`*` rejected in production) |
| `DATABASE_URL` | *(empty)* | PostgreSQL SQLAlchemy URL (`postgresql+psycopg://...`) |
| `JWT_SECRET_KEY` | *(empty)* | **Required ≥32 chars in production** for signing JWTs & OAuth state |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |
| `JWT_ISSUER` / `JWT_AUDIENCE` | `acadly-api` / `acadly-web` | JWT issuer/audience claims |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Short-lived access JWT TTL |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Rotating refresh token & session TTL |
| `EMAIL_VERIFICATION_EXPIRE_HOURS` | `24` | Email verification token TTL |
| `PASSWORD_RESET_EXPIRE_MINUTES` | `30` | Password reset token TTL |
| `MAX_FAILED_LOGIN_ATTEMPTS` | `5` | Failed logins before temporary lockout |
| `ACCOUNT_LOCKOUT_MINUTES` | `15` | Temporary lockout duration |
| `COOKIE_SECURE` | *(auto)* | Defaults to `true` in staging/production, `false` locally |
| `COOKIE_SAMESITE` | `lax` | Cookie `SameSite` policy |
| `GOOGLE_CLIENT_ID` | *(empty)* | Google Cloud OAuth 2.0 client ID |
| `GOOGLE_CLIENT_SECRET` | *(empty)* | Google Cloud OAuth 2.0 client secret |
| `GOOGLE_REDIRECT_URI` | `http://localhost:3000/auth/callback` | Registered OAuth redirect URI |
| `EMAIL_PROVIDER` | `console` | `console` (dev/test only) or `smtp` (production) |
| `EMAIL_FROM_ADDRESS` | `no-reply@acadly.local` | Sender address for auth emails |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USERNAME` / `SMTP_PASSWORD` / `SMTP_USE_TLS` | *(empty)* | SMTP provider settings |
| `AWS_REGION` / `AWS_S3_BUCKET` / `AWS_KMS_KEY_ID` / `AWS_SECRETS_MANAGER_SECRET_NAME` / `CLOUDWATCH_LOG_GROUP` | placeholders | AWS deployment placeholders |


## Phase 7 — Chat & Malware Scanning Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `CHAT_MAX_MESSAGE_LENGTH` | `4000` | Maximum character length per chat message |
| `MAX_ORDER_ATTACHMENT_BYTES` | `20971520` (20 MB) | Maximum size per order/conversation attachment |
| `RATE_LIMIT_CHAT_SEND_MAX` / `_WINDOW_SECONDS` | `30` / `60` | Per-user message send rate limit |
| `RATE_LIMIT_ORDER_UPLOAD_MAX` / `_WINDOW_SECONDS` | `15` / `300` | Per-user order attachment upload rate limit |
| `MALWARE_SCAN_ENABLED` | `false` | Enable ClamAV (`clamd`) TCP scanning |
| `MALWARE_SCAN_HOST` / `MALWARE_SCAN_PORT` | `None` / `3310` | ClamAV daemon host and port |
| `FILE_ALLOW_UNSCANNED_DOWNLOADS` | `false` | Non-production opt-in only; ignored when `APP_ENV=production` |


## Phase 8 (Revised) — Manual Payments & Location Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `PAYMENT_REQUIRE_BEFORE_WORK` | `true` | Blocks `vendor_start_order` until admin verifies manual payment (`SUCCEEDED`) |
| `MAX_PAYMENT_PROOF_BYTES` | `10485760` (10 MB) | Maximum receipt/proof file size |
| `RATE_LIMIT_PAYMENT_SUBMIT_MAX` / `_WINDOW_SECONDS` | `10` / `300` | Per-user manual payment submission limit |
| `DEFAULT_SERVICE_CITY` | `Indore` | Initial active operational city |
| `NEARBY_RADII_KM` | `5,10,15` | Configurable Haversine expansion radii |
| `RATE_LIMIT_NEARBY_SEARCH_MAX` / `_WINDOW_SECONDS` | `60` / `60` | Per-IP nearby discovery limit |
