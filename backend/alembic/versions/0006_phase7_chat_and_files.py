"""Phase 7: Order-linked chat conversations, messages, read states, file records & audit events.

Revision ID: 0006_phase7_chat_files
Revises: 0005_phase6_orders
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_phase7_chat_files"
down_revision: str | None = "0005_phase6_orders"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "order_conversations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("conversation_reference_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("channel", sa.String(length=40), nullable=False),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("order_id", "channel", name="uq_order_conversations_order_channel"),
    )
    op.create_index("ix_order_conversations_order_id", "order_conversations", ["order_id"])
    op.create_index(
        "ix_order_conversations_conversation_reference_id",
        "order_conversations",
        ["conversation_reference_id"],
    )
    op.create_index(
        "ix_order_conversations_order_channel", "order_conversations", ["order_id", "channel"]
    )
    op.create_index(
        "ix_order_conversations_last_message_at", "order_conversations", ["last_message_at"]
    )

    op.create_table(
        "order_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "conversation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("order_conversations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "sender_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("sender_role", sa.String(length=24), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_moderated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "moderated_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("moderation_reason", sa.Text(), nullable=True),
        sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_order_messages_conversation_id", "order_messages", ["conversation_id"])
    op.create_index("ix_order_messages_order_id", "order_messages", ["order_id"])
    op.create_index("ix_order_messages_sender_user_id", "order_messages", ["sender_user_id"])
    op.create_index("ix_order_messages_created_at", "order_messages", ["created_at"])
    op.create_index(
        "ix_order_messages_conv_created", "order_messages", ["conversation_id", "created_at"]
    )

    op.create_table(
        "order_conversation_read_states",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "conversation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("order_conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "last_read_message_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("order_messages.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("last_read_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conversation_id", "user_id", name="uq_conv_read_state_conv_user"),
    )
    op.create_index(
        "ix_order_conversation_read_states_conversation_id",
        "order_conversation_read_states",
        ["conversation_id"],
    )
    op.create_index(
        "ix_order_conversation_read_states_user_id",
        "order_conversation_read_states",
        ["user_id"],
    )

    op.create_table(
        "order_file_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("order_conversations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "message_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("order_messages.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "uploaded_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("uploader_role", sa.String(length=24), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("original_filename", sa.String(length=160), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("storage_backend", sa.String(length=16), nullable=False, server_default="local"),
        sa.Column("storage_key", sa.String(length=320), nullable=False, unique=True),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column(
            "scan_status", sa.String(length=24), nullable=False, server_default="PENDING_SCAN"
        ),
        sa.Column(
            "scan_engine", sa.String(length=64), nullable=False, server_default="unconfigured"
        ),
        sa.Column("scan_detail", sa.Text(), nullable=True),
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("size_bytes > 0", name="ck_order_files_size_positive"),
        sa.CheckConstraint("version_number >= 1", name="ck_order_files_version_positive"),
    )
    op.create_index("ix_order_file_records_order_id", "order_file_records", ["order_id"])
    op.create_index(
        "ix_order_file_records_conversation_id", "order_file_records", ["conversation_id"]
    )
    op.create_index("ix_order_file_records_message_id", "order_file_records", ["message_id"])
    op.create_index(
        "ix_order_file_records_uploaded_by_user_id", "order_file_records", ["uploaded_by_user_id"]
    )
    op.create_index("ix_order_file_records_created_at", "order_file_records", ["created_at"])
    op.create_index(
        "ix_order_files_order_category", "order_file_records", ["order_id", "category"]
    )
    op.create_index("ix_order_files_scan_status", "order_file_records", ["scan_status"])

    op.create_table(
        "chat_audit_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("order_conversations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "file_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("order_file_records.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "actor_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_role", sa.String(length=24), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_chat_audit_events_order_id", "chat_audit_events", ["order_id"])
    op.create_index("ix_chat_audit_events_action", "chat_audit_events", ["action"])
    op.create_index("ix_chat_audit_events_created_at", "chat_audit_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("chat_audit_events")
    op.drop_table("order_file_records")
    op.drop_table("order_conversation_read_states")
    op.drop_table("order_messages")
    op.drop_table("order_conversations")
