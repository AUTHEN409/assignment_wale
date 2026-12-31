"""Phase 12: Admin Control Center tables (audit events, moderation, announcements, settings).

Revision ID: 0014_phase12_admin_ops
Revises: 0013_phase10_notifications
Create Date: 2027-01-01
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_phase12_admin_ops"
down_revision: str | None = "0013_phase10_notifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "admin_audit_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "actor_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("outcome", sa.String(length=16), nullable=False, server_default="SUCCESS"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_admin_audit_events_actor_user_id", "admin_audit_events", ["actor_user_id"])
    op.create_index("ix_admin_audit_events_action", "admin_audit_events", ["action"])
    op.create_index("ix_admin_audit_events_entity_type", "admin_audit_events", ["entity_type"])
    op.create_index("ix_admin_audit_events_created_at", "admin_audit_events", ["created_at"])
    op.create_index("ix_admin_audit_entity", "admin_audit_events", ["entity_type", "entity_id"])
    op.create_index(
        "ix_admin_audit_actor_created", "admin_audit_events", ["actor_user_id", "created_at"]
    )

    op.create_table(
        "moderation_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "reporter_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=240), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="OPEN"),
        sa.Column("action_taken", sa.String(length=64), nullable=True),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_moderation_reports_entity_type", "moderation_reports", ["entity_type"])
    op.create_index("ix_moderation_reports_entity_id", "moderation_reports", ["entity_id"])
    op.create_index("ix_moderation_reports_status", "moderation_reports", ["status"])
    op.create_index("ix_moderation_reports_created_at", "moderation_reports", ["created_at"])
    op.create_index(
        "ix_moderation_reports_status_created", "moderation_reports", ["status", "created_at"]
    )

    op.create_table(
        "platform_announcements",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("target_audience", sa.String(length=24), nullable=False, server_default="ALL"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_platform_announcements_is_active", "platform_announcements", ["is_active"])
    op.create_index(
        "ix_platform_announcements_created_at", "platform_announcements", ["created_at"]
    )

    op.create_table(
        "platform_settings",
        sa.Column("key", sa.String(length=80), primary_key=True, nullable=False),
        sa.Column("value_json", sa.JSON(), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column(
            "updated_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("platform_settings")
    op.drop_index("ix_platform_announcements_created_at", table_name="platform_announcements")
    op.drop_index("ix_platform_announcements_is_active", table_name="platform_announcements")
    op.drop_table("platform_announcements")
    op.drop_index("ix_moderation_reports_status_created", table_name="moderation_reports")
    op.drop_index("ix_moderation_reports_created_at", table_name="moderation_reports")
    op.drop_index("ix_moderation_reports_status", table_name="moderation_reports")
    op.drop_index("ix_moderation_reports_entity_id", table_name="moderation_reports")
    op.drop_index("ix_moderation_reports_entity_type", table_name="moderation_reports")
    op.drop_table("moderation_reports")
    op.drop_index("ix_admin_audit_actor_created", table_name="admin_audit_events")
    op.drop_index("ix_admin_audit_entity", table_name="admin_audit_events")
    op.drop_index("ix_admin_audit_events_created_at", table_name="admin_audit_events")
    op.drop_index("ix_admin_audit_events_entity_type", table_name="admin_audit_events")
    op.drop_index("ix_admin_audit_events_action", table_name="admin_audit_events")
    op.drop_index("ix_admin_audit_events_actor_user_id", table_name="admin_audit_events")
    op.drop_table("admin_audit_events")
