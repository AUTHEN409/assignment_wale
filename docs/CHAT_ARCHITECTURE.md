# Secure Chat Architecture (Phase 7)

## Overview

Phase 7 implements order-linked messaging across three isolated channels, reusing the Phase 6 `Order.conversation_reference_id` hook without mixing user-visible messages with admin-only internal notes (`order_internal_notes`).

## Channels & Authorization Matrix

| Channel | CLIENT | VENDOR (Assigned) | ADMIN | Outsider |
| --- | --- | --- | --- | --- |
| `CLIENT_VENDOR_ADMIN_GROUP` | Read / Send | Read / Send | Read / Send / Lock / Moderate | `404` |
| `ADMIN_CLIENT` | Read / Send | `404` (hidden) | Read / Send / Lock / Moderate (audited) | `404` |
| `ADMIN_VENDOR` | `404` (hidden) | Read / Send | Read / Send / Lock / Moderate (audited) | `404` |

Returning `404 Not Found` on unauthorized channel/order access prevents conversation ID enumeration.

## Real-Time Transport Decision: REST Polling vs. WebSockets

No Redis or distributed pub/sub broker is provisioned in this monorepo, and ECS Fargate runs stateless FastAPI tasks behind a load balancer. Multi-instance WebSocket broadcasting cannot be reliably operated without a shared broker.

Therefore, Phase 7 implements **authenticated REST polling** (`OrderChatPanel` polls every 15 seconds while `document.visibilityState === "visible"`, pauses when hidden, and supports manual refresh). Re-evaluate WebSockets only when Redis/ElastiCache or AWS API Gateway WebSockets is provisioned.

## Message Immutability & Moderation

- Messages are immutable to clients and vendors (no silent edit/delete endpoints).
- Sender identity and role (`sender_user_id`, `sender_role`) are strictly derived server-side from the authenticated session.
- Empty/whitespace/null-byte payloads are rejected; max length is enforced via `CHAT_MAX_MESSAGE_LENGTH` (default `4000`).
- Administrators can moderate a message via `POST /api/v1/admin/messages/{message_id}/moderate` with a mandatory reason. Moderation sets `is_moderated = true`, replaces displayed text with `[Message removed by administrator moderation]`, and writes an immutable `chat_audit_events` row.
- Administrators can lock/unlock a conversation via `POST /api/v1/admin/conversations/{conversation_id}/lock`.

## Read/Unread Tracking

`order_conversation_read_states` tracks `(conversation_id, user_id)` with `last_read_message_id` and `last_read_at`. Unread counts exclude messages sent by the authenticated user.

## Strictly Separate Internal Notes

`order_internal_notes` (Phase 6) are NEVER queried, joined, or serialized by any Phase 7 chat endpoint.


## Read-State Integrity Validation (Remediation)
- `POST /api/v1/conversations/{conversation_id}/read` validates `last_read_message_id` whenever non-null: the referenced message must exist **and** belong to the exact same `conversation_id`, otherwise `400 Bad Request` is returned and `order_conversation_read_states` is untouched.
- Passing `last_read_message_id: null` remains supported to mark current timestamp as read.
