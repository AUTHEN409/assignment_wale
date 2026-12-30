# Phase 9: Accounting, Vendor Payouts & Manual Refunds Architecture

Assignment Wale uses an **immutable, append-only double-entry accounting ledger** for all client payments, platform commission revenue, writer payouts, and manual client refunds.

## Business Model Rules

- **Commission**: Configurable default `10%` stored in `PlatformPricingPolicy.commission_rate_pct`. Every `Order` stores its immutable snapshot (`platform_commission_amount` and `writer_expected_earnings`) at acceptance time. Later policy edits never change existing orders.
- **Client Payments**: Collected exclusively by the platform (UPI / bank transfer / cash where configured) and manually verified by an authenticated `ADMIN` (reusing Phase 8). **No Razorpay, Stripe, online gateways, or automated bank transfers.**
- **Writer Earnings**: Become available for payout immediately when an order with verified payment transitions to `COMPLETED`.
- **Writer Payouts**: Recorded manually by an `ADMIN` after transferring funds via UPI or bank transfer, storing amount, UTR / transaction reference, payment date, payment method, and approving admin ID.
- **Client Refunds**: Full and partial manual refunds requested by the owning `CLIENT`, reviewed/approved/rejected by an `ADMIN`, and marked `PAID` only after manual refund transfer with a unique UTR / transaction reference.

## Chart of Accounts

| Account Code | Type | Purpose |
| --- | --- | --- |
| `PLATFORM_CASH` | `ASSET` | Verified funds held in platform bank/UPI accounts |
| `CLIENT_FUNDS_HELD` | `LIABILITY` | Client payments received but not yet completed/earned |
| `PLATFORM_COMMISSION_REVENUE` | `REVENUE` | Recognized platform commission earned on completed orders |
| `REFUND_PAYABLE` | `LIABILITY` | Reserved platform refund liability account |
| `WRITER_PAYABLE:{vendor_profile_id}` | `LIABILITY` | Exact balance owed to a specific writer |

## Journal Entries Posted

1. **Verified Client Payment** (`payment_verified:{payment_id}`):
   - `DR PLATFORM_CASH` / `CR CLIENT_FUNDS_HELD`
2. **Order Completion Recognition** (`order_completed:{order_id}`):
   - `DR CLIENT_FUNDS_HELD` (agreed amount)
   - `CR PLATFORM_COMMISSION_REVENUE` (immutable snapshot commission)
   - `CR WRITER_PAYABLE:{vendor_profile_id}` (immutable snapshot writer earnings)
3. **Manual Writer Payout** (`payout_paid:{payout_id}`):
   - `DR WRITER_PAYABLE:{vendor_profile_id}` / `CR PLATFORM_CASH`
4. **Manual Client Refund** (`refund_paid:{refund_id}`):
   - If order is not completed: `DR CLIENT_FUNDS_HELD` / `CR PLATFORM_CASH`
   - If order is completed: proportional reversal `DR PLATFORM_COMMISSION_REVENUE` + `DR WRITER_PAYABLE:{vendor_profile_id}` / `CR PLATFORM_CASH`

## Integrity & Concurrency Guarantees

- Strictly `Decimal` / `Numeric(12, 2)` arithmetic (no floating-point money math).
- `post_journal_entry()` enforces `SUM(DEBIT) == SUM(CREDIT)` and idempotency via unique `journal_entries.idempotency_key`.
- Database `CHECK (amount > 0)` constraints on `ledger_lines`, `vendor_payouts`, and `manual_refunds`.
- Unique constraints on `vendor_payouts.transaction_reference` and `manual_refunds.transaction_reference`.
- PostgreSQL row-level locking (`SELECT ... FOR UPDATE`) on `vendor_profiles`, `ledger_accounts`, and `manual_refunds` during payout recording and refund transitions.
- All administrative financial actions are recorded in immutable `financial_audit_events`.

> **Environment Disclosure:** Automated tests run on in-memory SQLite (where `WITH FOR UPDATE` is a no-op). Live PostgreSQL migration execution and concurrent row-locking must be validated in staging before production rollout.


---

## Phase 9 Remediation — Explicit Writer Recovery & Refund Destination Verification (`0012`)

### 1. Explicit Writer Refund Recovery (`WRITER_RECEIVABLE`)
- Added per-vendor asset account `WRITER_RECEIVABLE:{vendor_profile_id}`.
- On `COMPLETED` order refunds (`post_refund_paid_entry`):
  - Computes proportional commission reversal (`comm_rev`) and writer share (`writer_rev = amt - comm_rev`).
  - Reverses `WRITER_PAYABLE:{vendor_id}` **only up to its available positive balance** (`payable_offset = min(writer_rev, payable_bal)`), so **`WRITER_PAYABLE` never becomes negative**.
  - Books any already-paid excess (`receivable_excess = writer_rev - payable_offset`) as `DR WRITER_RECEIVABLE:{vendor_id}`.
- When a future order completes (`post_order_completed_entry` → `recover_writer_receivable`):
  - Automatically offsets outstanding `WRITER_RECEIVABLE` against new `WRITER_PAYABLE` via a **separate balanced, immutable `WRITER_RECEIVABLE_RECOVERY` journal entry** (`DR WRITER_PAYABLE / CR WRITER_RECEIVABLE`) with unique `idempotency_key = f"receivable_recovery:{order_id}"`.
- **Numerical Example (₹1,000 order, 10% commission = ₹100, writer share = ₹900):**
  1. Writer fully paid `₹900.00` → `WRITER_PAYABLE = ₹0.00`.
  2. Client receives partial refund `₹200.00` → `DR PLATFORM_COMMISSION_REVENUE ₹20.00`, `DR WRITER_RECEIVABLE ₹180.00`, `CR PLATFORM_CASH ₹200.00`. (`WRITER_PAYABLE` stays `₹0.00`.)
  3. Writer completes Order 2 (`₹1,000.00`) → Recognition posts `CR WRITER_PAYABLE ₹900.00`, then automatic recovery posts `DR WRITER_PAYABLE ₹180.00 / CR WRITER_RECEIVABLE ₹180.00`.
  4. Result: `WRITER_RECEIVABLE = ₹0.00`, genuinely available `WRITER_PAYABLE = ₹720.00`.

### 2. Client Refund Destination Verification
- Added destination and verification columns to `manual_refunds` via reversible migration `0012_phase9_recovery_refund_dest`.
- Client refund requests require `destination_ownership_confirmed = true` and validate destination details (`ORIGINAL_SOURCE`, `UPI`, or `BANK_TRANSFER`).
- Sensitive values (`destination_upi_id`, `destination_account_number`, `destination_ifsc_code`) are strictly **masked** in API responses (`ra***@okaxis`, `********9012`, `HDFC*******`) and never logged in full.
- Lifecycle remains strictly gated:
  1. `REQUESTED` (unverified)
  2. `POST /api/v1/admin/finance/refunds/{refund_id}/verify-destination` → `destination_verified = true`
  3. `POST /api/v1/admin/finance/refunds/{refund_id}/approve` → `APPROVED` (blocked with `409` if unverified)
  4. `POST /api/v1/admin/finance/refunds/{refund_id}/mark-paid` → `PAID` (blocked with `409` if not `APPROVED`, unverified, or duplicate UTR)
