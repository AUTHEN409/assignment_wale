# Manual Payment Architecture (Phase 8 — Revised)

## Overview

Assignment Wale handles all initial payments **manually** (UPI, bank transfer, or cash). **No online payment gateway (no Razorpay)**, no automatic payment approval, and no fake success mechanisms exist in the system.

## Workflow & Lifecycle

1. Admin configures real payment instructions via `PUT /api/v1/admin/payment-settings` (`is_enabled=true` + UPI/bank details or `CASH`). No real bank details are invented or hardcoded.
2. Client opens an eligible confirmed order and views explicitly approved public instructions (`GET /api/v1/client/payment-instructions`). If incomplete, submissions are blocked with `503 Service Unavailable`.
3. Client submits manual payment details + optional receipt proof (`POST /api/v1/client/orders/{order_id}/payments`). Amount and currency derive strictly from `orders.agreed_amount` / `orders.currency`.
4. Payment enters `SUBMITTED`. Uploading proof alone **never** marks a payment as paid.
5. Admin inspects the submission, checks bank/UPI statements independently, optionally marks `UNDER_REVIEW`, and calls `approve` or `reject` (mandatory reason).
6. **Only admin approval** transitions `payment.status` and `orders.payment_status` to `SUCCEEDED` atomically under PostgreSQL row locks (`SELECT ... FOR UPDATE`).
7. Rejected submissions remain immutable; clients submit a new payment row to retry.

## Payment Statuses & Transitions

Supported statuses: `PENDING`, `SUBMITTED`, `UNDER_REVIEW`, `SUCCEEDED`, `REJECTED`, `FAILED`, `CANCELLED`.
Refunds, vendor payouts, withdrawals, and accounting ledgers are **not** implemented in Phase 8.

## Order Execution Gate & Privacy

- `PAYMENT_REQUIRE_BEFORE_WORK=true` blocks `vendor_start_order` (`409 Conflict`) until `order.payment_status == "SUCCEEDED"`.
- Payment proofs are stored via the existing private `StorageBackend` under `payment-proofs/{order_id}/{uuid}{ext}` with MIME/extension/magic-byte validation and SHA-256 checksums. Only the owning client and `ADMIN` can download proofs (`404` for vendors and outsiders).


## Method-Specific Settings Validation (Remediation)
- `UPI` requires a valid UPI ID matching `^[A-Za-z0-9._-]{2,64}@[A-Za-z0-9.-]{2,64}$` or a `upi_qr_url`.
- `BANK_TRANSFER` requires all four fields: `bank_account_holder`, `bank_name`, `bank_account_number`, and `bank_ifsc`.
- `CASH` requires explicit `instructions` (minimum 10 characters).
- Enabling manual payments (`is_enabled=true`) with any incomplete accepted method returns `422 Unprocessable Content`. Only fully configured methods are exposed to clients or accepted on submission.
