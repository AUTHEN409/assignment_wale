# Secure File Management Architecture (Phase 7)

## Overview

Phase 7 extends the Phase 3 `StorageBackend` abstraction (`backend/app/services/storage.py`) to support private, order/conversation-linked file uploads, versioning, integrity checksums, honest malware-scanning state tracking, and authenticated downloads.

## Storage & Key Design

- **Private keys only:** Files are saved under `orders/{order_id}/{uuid4_hex}{ext}` using UUID-based keys.
- **No path exposure:** `storage_key` and filesystem roots are strictly omitted from every Pydantic response schema.
- **Duplicate filename versioning:** Uploading the same sanitized filename within the same `(order_id, category)` increments `version_number` (`v1`, `v2`, …) without overwriting previous versions.
- **Allowlist & Magic Bytes:** Reuses `ALLOWED_DOCUMENT_TYPES` (`.pdf`, `.txt`, `.docx`, `.png`, `.jpg`, `.jpeg`, `.webp`). Rejects mismatched extensions, unsupported MIME types, and invalid magic bytes (e.g. `MZ` executable disguised as `.pdf`).
- **Size limit & Integrity:** Enforces `MAX_ORDER_ATTACHMENT_BYTES` (default 20 MB) and stores a 64-char SHA-256 checksum on every `order_file_records` row.
- **S3 Readiness:** `LocalStorageBackend` is used for local dev/tests; `storage_backend="s3"` raises `503` until AWS S3 credentials/bucket wiring is completed in deployment.

## Malware Scanning & Download Gate

Implemented in `backend/app/services/malware_scanner.py`:
- **Never fake clean scans:** When `MALWARE_SCAN_ENABLED=false` (default in dev/test because ClamAV is not installed), uploaded files are stored with `scan_status = "PENDING_SCAN"` and `scan_engine = "unconfigured"`.
- **Production default blocks unscanned downloads:** `FILE_ALLOW_UNSCANNED_DOWNLOADS=false` prevents downloading `PENDING_SCAN`, `SCAN_FAILED`, or `INFECTED` files (`403 Forbidden`). Even if explicitly enabled for local testing, `is_production=true` always overrides it to `false`, and `INFECTED` files can never be downloaded.
- **Production setup:** Deploy a reachable ClamAV daemon (`clamd`), set `MALWARE_SCAN_ENABLED=true`, `MALWARE_SCAN_HOST=<host>`, `MALWARE_SCAN_PORT=3310`, and keep `FILE_ALLOW_UNSCANNED_DOWNLOADS=false`.

## Safe Download Headers

`GET /api/v1/order-files/{file_id}/download` verifies authentication, order ownership, channel authorization, and scan policy, writes a `FILE_DOWNLOADED` row to `chat_audit_events`, and responds with:
- `Content-Disposition: attachment; filename="<sanitized>"`
- `X-Content-Type-Options: nosniff`
- `Cache-Control: private, no-store`


## Concurrent Versioning & Storage/DB Failure Consistency (Remediation)
- **PostgreSQL-only row lock:** `lock_order_for_file_versioning(db, order_id)` locks the parent `orders` row (`SELECT id FROM orders WHERE id = :id FOR UPDATE`) for the duration of the upload transaction, covering both `next_file_version(...)` and `OrderFileRecord` insertion. SQLite ignores row locks; live PostgreSQL concurrency verification is still required in staging/production.
- **Unique version constraint:** Migration `0007_phase7_file_version_uq` adds `uq_order_files_order_cat_name_version` on `(order_id, category, original_filename, version_number)`. Conflicts return `409 Conflict` without overwriting existing records.
- **Orphan cleanup on DB failure:** If `storage.save(storage_key, data)` succeeds but the DB transaction fails (`IntegrityError` or any other exception), `db.rollback()` runs and `storage.delete(storage_key)` attempts best-effort cleanup of **only the newly generated UUID key**. Cleanup failures are logged at `WARNING` without masking the original exception.
