# Authentication & Authorization Architecture (Phase 2)

## Overview

Acadly uses **cookie-based, server-tracked sessions** paired with short-lived signed JWT access tokens and opaque rotating refresh tokens stored **only as SHA-256 hashes** in PostgreSQL. No authentication tokens are ever stored in `localStorage` or `sessionStorage`.

## Password & Token Lifecycle

1. **Password Hashing:** `argon2-cffi` (Argon2id) with safe recommended defaults. Minimum password rule: 10–128 characters containing uppercase, lowercase, and at least one digit.
2. **Access Token (JWT):** Short-lived (15 min default), signed with `JWT_SECRET_KEY` (mandatory ≥32 chars in production), carrying `sub`, `sid`, `roles`, `iss`, `aud`, `iat`, `exp`, `jti`, and `type="access"`. Stored in `acadly_access_token` (`HttpOnly`, `SameSite=Lax`, `Secure` in staging/production).
3. **Refresh Token (Opaque):** 48-byte URL-safe random token stored in `acadly_refresh_token` (`HttpOnly`, `Path=/api/v1/auth`). Database stores only its SHA-256 hex digest.
4. **Refresh Token Rotation & Reuse Detection:**
   - Every `POST /api/v1/auth/refresh` revokes the previous token, links `replaced_by_token_id`, and issues a new token in the same `family_id`.
   - Presenting an already-revoked refresh token triggers immediate revocation of the entire session and token family, logs `refresh_token_reuse_detected`, clears cookies, and returns `401`.
5. **CSRF Protection:** Double-submit cookie pattern (`acadly_csrf_token` cookie echoed in `X-CSRF-Token` header) enforced with constant-time comparison on cookie-authenticated mutations (`POST /refresh`, `POST /logout`, `DELETE /sessions/{id}`, `POST /oauth/onboarding`, `PATCH /admin/users/{id}/role`).

## Google OAuth 2.0 Flow

1. Frontend calls `GET /api/v1/auth/oauth/google/start` (returns `503` if unconfigured — never faked).
2. Backend generates random `state` and `nonce`, signs them into a short-lived `HttpOnly` cookie (`acadly_oauth_state`), and returns Google's authorization URL.
3. Frontend `/auth/callback` posts `code` and `state` to `POST /api/v1/auth/oauth/google/callback`.
4. Backend validates `state` (constant-time match against cookie), exchanges `code` via `httpx`, and verifies the Google ID token signature, issuer (`accounts.google.com` / `https://accounts.google.com`), audience (`GOOGLE_CLIENT_ID`), expiration, and `nonce` using `google-auth`.
5. New Google users are created with `onboarding_completed=False` and **no roles**. They must complete `POST /api/v1/auth/oauth/onboarding` choosing strictly `CLIENT` or `VENDOR` (`ADMIN` rejected with `422`).

## Role-Based Access Control (RBAC)

- **Roles:** `CLIENT`, `VENDOR`, `ADMIN`.
- **Extensible Admin Subroles:** `user_roles.admin_subrole` (nullable) prepares for future admin staff tiers without implementing staff management yet.
- **Anti-Escalation Controls:**
  - Public registration and OAuth onboarding strictly allow `CLIENT` or `VENDOR`.
  - Backend database roles are always the source of truth on every request (`require_roles(...)`).
  - Only `ADMIN` can call `PATCH /api/v1/admin/users/{user_id}/role`, and admins cannot remove their own `ADMIN` role.
  - Frontend `RoleGuard` redirects unauthenticated users to `/login?next=<path>`, routes incomplete OAuth users to `/auth/callback?onboarding=1`, and displays `403 Access Denied` for cross-role access.

## API Endpoints (`/api/v1`)

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `POST` | `/auth/register` | Public (rate-limited) | Register `CLIENT` or `VENDOR` |
| `POST` | `/auth/login` | Public (rate-limited + lockout) | Sign in with email & password |
| `POST` | `/auth/refresh` | Refresh cookie + CSRF | Rotate refresh token & reissue access JWT |
| `POST` | `/auth/logout` | Authenticated + CSRF | Revoke session & clear cookies |
| `GET` | `/auth/me` | Authenticated | Current user profile & authoritative roles |
| `GET` | `/auth/sessions` | Authenticated | List active sessions for current user |
| `DELETE` | `/auth/sessions/{session_id}` | Authenticated + CSRF | Revoke a specific session |
| `POST` | `/auth/verify-email` | Public | Consume single-use email verification token |
| `POST` | `/auth/resend-verification` | Public (rate-limited) | Enumeration-safe verification resend |
| `POST` | `/auth/forgot-password` | Public (rate-limited) | Enumeration-safe password reset request |
| `POST` | `/auth/reset-password` | Public (rate-limited) | Consume single-use reset token & revoke all sessions |
| `GET` | `/auth/oauth/google/start` | Public | Start Google OAuth with signed state & nonce cookie |
| `POST` | `/auth/oauth/google/callback` | Public + OAuth state cookie | Validate state, nonce & ID token; create session |
| `POST` | `/auth/oauth/onboarding` | Authenticated + CSRF | One-time `CLIENT`/`VENDOR` role selection for OAuth users |
| `GET` | `/client/me` | `CLIENT` | Verify client portal authorization |
| `GET` | `/vendor/me` | `VENDOR` | Verify vendor portal authorization |
| `GET` | `/admin/me` | `ADMIN` | Verify admin portal authorization |
| `PATCH` | `/admin/users/{user_id}/role` | `ADMIN` + CSRF | Admin-only role assignment (audited) |
