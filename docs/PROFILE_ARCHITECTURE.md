# Profile Management Architecture (Phase 3)

## Overview

Phase 3 adds privacy-safe **Client Profiles**, comprehensive **Vendor Profiles**, a **pluggable Media Storage Abstraction**, a **backend-driven Profile Completion Engine**, and an **Admin-controlled Vendor Verification Workflow**. No marketplace search, discovery, or hiring features (Phase 4) are included.

## Storage Abstraction (`backend/app/services/storage.py`)

- `StorageBackend` protocol defines `save(key, data)`, `read(key)`, and `delete(key)`.
- `LocalStorageBackend` stores objects under `STORAGE_LOCAL_ROOT` using UUID keys with strict path-traversal protection.
- Designed to be replaced cleanly by `S3StorageBackend` in AWS production without altering DB records or profile endpoints.
- **Database stores metadata & storage references only** (`media_files`), never raw file bytes.
- Every upload validates non-empty payload, size limit (`MAX_PROFILE_PHOTO_BYTES` / `MAX_DOCUMENT_FILE_BYTES`), allowlisted MIME type & extension, and **magic-byte signature checks** (PNG, JPEG, WebP, PDF, DOCX, TXT).
- Private files are served only through `GET /api/v1/media/{media_id}/content` after checking ownership or `ADMIN` role, with `X-Content-Type-Options: nosniff`.

## Backend-Driven Profile Completion Engine (`backend/app/services/profile_completion.py`)

Frontend-supplied completion values are never trusted or accepted.
- **Client (5 criteria, 20% each):** basic identity, profile photo, location (`country` + `city`), preferred language, bio (≥10 chars).
- **Vendor (10 criteria, 10% each):** basic identity, profile photo, headline (≥8 chars), bio (≥20 chars), education, subjects, languages, work preferences, portfolio/sample, availability (`timezone` + hours/weekly schedule).
- Reaching 100% completion moves a vendor from `INCOMPLETE` to `DRAFT` — it **never** automatically grants `VERIFIED`.

## Vendor Verification State Machine

States: `DRAFT`, `INCOMPLETE`, `SUBMITTED`, `UNDER_REVIEW`, `VERIFIED`, `REJECTED`, `SUSPENDED`.
- Vendor submits a **100% complete** profile (`POST /api/v1/vendor/profile/submit-verification`).
- Admin reviews via `/api/v1/admin/vendor-verifications*` and can **approve**, **reject** (mandatory reason), or **suspend** (mandatory reason).
- Every transition writes an immutable `vendor_verification_logs` audit row (`reviewer_user_id`, `action`, `previous_status`, `new_status`, `reason`, `created_at`).
- Suspended vendors are blocked (`403`) from modifying profile records or resubmitting verification.
