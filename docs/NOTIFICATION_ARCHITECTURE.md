# Phase 10: Notification Architecture & Operational UI

## Design Principles
- **Transaction-Safe Persistence:** `create_notification()` adds rows to the caller's active SQLAlchemy session **without committing**, so notifications never survive a rolled-back business transaction.
- **Deduplication:** Nullable unique `dedupe_key` prevents duplicate notifications on retries or repeated requests.
- **Strict Ownership:** Every notification belongs to `user_id`. Cross-user access returns `404 Not Found`. All mark-read mutations enforce double-submit CSRF tokens and are idempotent.
- **Privacy by Default:** Notifications and emails **never** include passwords, tokens, raw bank account numbers, UPI IDs, IFSC codes, or private chat message contents.

## Event-to-Recipient Mapping

| Event | Notification Type | Recipients | Email Alert |
| --- | --- | --- | --- |
| Quotation requested | `QUOTATION_REQUESTED` | Assigned vendor | No |
| Quotation sent | `QUOTATION_SENT` | Client | Yes (best-effort) |
| Quotation accepted | `QUOTATION_ACCEPTED` | Vendor | Yes (best-effort) |
| Quotation rejected / declined | `QUOTATION_REJECTED` | Counterparty | No |
| Order confirmed (created) | `ORDER_CONFIRMED` | Client | No |
| Order status changed | `ORDER_STATUS_CHANGED` | Counterparty (not actor) | No |
| Order submitted | `ORDER_SUBMITTED` | Client | Yes (best-effort) |
| Order completed | `ORDER_COMPLETED` | Client & Vendor | Yes (vendor) |
| Order disputed | `ORDER_DISPUTED` | Admins & non-actor party | No |
| Payment submitted | `PAYMENT_SUBMITTED` | Active admins | No |
| Payment approved | `PAYMENT_APPROVED` | Client & Vendor | Yes (client) |
| Payment rejected | `PAYMENT_REJECTED` | Client | Yes (client) |
| Payout recorded | `PAYOUT_RECORDED` | Vendor | Yes (best-effort) |
| Refund destination verified | `REFUND_DESTINATION_VERIFIED` | Client | No |
| Refund approved / rejected | `REFUND_APPROVED` / `REFUND_REJECTED` | Client | No |
| Refund paid | `REFUND_PAID` | Client | Yes (best-effort) |
| New chat message | `CHAT_MESSAGE` | Authorized participants except sender (no message text) | No |
| Vendor verification approved / rejected | `VERIFICATION_APPROVED` / `VERIFICATION_REJECTED` | Vendor | Yes (best-effort) |

## Email Delivery Limitation
- Emails are dispatched **synchronously** through the existing `EmailService` (SMTP in production, safe console log in dev/test).
- Failures are caught and logged in `send_notification_email_safe()` and **never roll back** completed business transactions.
- **Guaranteed delivery** is not claimed because there is no background queue/outbox worker in Phase 10.
