# Pricing & Quotation Engine Architecture (Phase 5)

## Overview

Phase 5 adds a server-side, **Decimal-precise Pricing & Quotation Engine** supporting writer-specific rates, platform-wide policy guardrails, versioned immutable quotation snapshots, client/vendor quotation workflows, and admin pricing governance. No payment gateway, payout processing, order management, chat, or Notes Marketplace implementation is included.

## Monetary Precision & Calculation Engine (`backend/app/services/pricing_engine.py`)

- All financial calculations use Python `Decimal` and SQLAlchemy `Numeric(12, 2)` with `ROUND_HALF_UP` to `0.01` — **never `float`**.
- Supported pricing models: `FIXED`, `PER_PAGE`, `PER_WORD`, `PER_HOUR`, `CUSTOM_QUOTE`.
- Urgency buckets derived strictly from server UTC time-to-deadline: `UNDER_24H`, `UNDER_48H`, `UNDER_72H`, `STANDARD`.
- Outputs clearly separate: `base_amount`, `quantity_amount`, `complexity_charge`, `urgency_charge`, `additional_charge`, `discount_amount`, `subtotal_amount`, `platform_commission_rate_pct`, `platform_commission_amount`, `writer_expected_earnings`, and `client_total_payable`.
- Every quotation stores a full immutable `pricing_snapshot` JSON object so later edits to vendor rates or platform commission **never mutate historical quotes**.

## Future Notes Marketplace Compatibility

- `platform_pricing_policies` is keyed by `policy_scope`:
  - `WRITER_QUOTATION` (active in Phase 5)
  - `NOTES_MARKETPLACE` (isolated policy scope ready for future individual note listing prices and commissions without modifying writer quotation workflows)

## Quotation Lifecycle

- Request states: `REQUESTED` → `QUOTED` → `ACCEPTED` | `REJECTED` | `CANCELLED` | `EXPIRED`.
- Quote version states: `PENDING` → `SUPERSEDED` (on revision) | `ACCEPTED` | `REJECTED` | `EXPIRED` | `WITHDRAWN`.
- Accepting a quote uses `SELECT ... FOR UPDATE` row-level locking on PostgreSQL, checks live UTC expiry, and records an immutable row in `quotation_status_history`.
- Accepted quotations retain `accepted_quote_id` on `quotation_requests` as the clean handoff key for future Phase 6 Order Management.
