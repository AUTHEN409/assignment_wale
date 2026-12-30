"""Phase 8 (Revised): Manual payments, Indore service areas & writer service location fields.

Revision ID: 0008_phase8_manual_pay_loc
Revises: 0007_phase7_file_version_uq
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_phase8_manual_pay_loc"
down_revision: str | None = "0007_phase7_file_version_uq"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Order payment & service location columns
    op.add_column(
        "orders",
        sa.Column(
            "payment_status", sa.String(length=24), nullable=False, server_default="PENDING"
        ),
    )
    op.create_index("ix_orders_payment_status", "orders", ["payment_status"])
    op.add_column("orders", sa.Column("service_address", sa.Text(), nullable=True))
    op.add_column("orders", sa.Column("service_area", sa.String(length=120), nullable=True))
    op.add_column("orders", sa.Column("service_city", sa.String(length=80), nullable=True))
    op.add_column("orders", sa.Column("service_state", sa.String(length=80), nullable=True))
    op.add_column("orders", sa.Column("service_pin_code", sa.String(length=12), nullable=True))
    op.add_column("orders", sa.Column("service_landmark", sa.String(length=160), nullable=True))
    op.add_column("orders", sa.Column("service_latitude", sa.Numeric(9, 6), nullable=True))
    op.add_column("orders", sa.Column("service_longitude", sa.Numeric(9, 6), nullable=True))

    # Vendor service location columns
    op.add_column("vendor_profiles", sa.Column("service_city", sa.String(length=80), nullable=True))
    op.create_index("ix_vendor_profiles_service_city", "vendor_profiles", ["service_city"])
    op.add_column(
        "vendor_profiles",
        sa.Column("service_areas", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "vendor_profiles",
        sa.Column("service_pin_codes", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column("vendor_profiles", sa.Column("service_latitude", sa.Float(), nullable=True))
    op.add_column("vendor_profiles", sa.Column("service_longitude", sa.Float(), nullable=True))
    op.add_column(
        "vendor_profiles",
        sa.Column("accepts_in_person", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "vendor_profiles",
        sa.Column("accepts_remote", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "manual_payment_settings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("upi_id", sa.String(length=120), nullable=True),
        sa.Column("upi_display_name", sa.String(length=120), nullable=True),
        sa.Column("bank_account_holder", sa.String(length=160), nullable=True),
        sa.Column("bank_name", sa.String(length=120), nullable=True),
        sa.Column("bank_account_number", sa.String(length=64), nullable=True),
        sa.Column("bank_ifsc", sa.String(length=20), nullable=True),
        sa.Column("upi_qr_url", sa.String(length=500), nullable=True),
        sa.Column("accepted_methods", sa.JSON(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column(
            "updated_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "client_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("payment_method", sa.String(length=24), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("transaction_reference", sa.String(length=120), nullable=True, unique=True),
        sa.Column("payment_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("client_notes", sa.Text(), nullable=True),
        sa.Column("proof_storage_key", sa.String(length=320), nullable=True, unique=True),
        sa.Column("proof_filename", sa.String(length=160), nullable=True),
        sa.Column("proof_mime_type", sa.String(length=120), nullable=True),
        sa.Column("proof_size_bytes", sa.Integer(), nullable=True),
        sa.Column("proof_sha256", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="SUBMITTED"),
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
    )
    op.create_index("ix_payments_order_id", "payments", ["order_id"])
    op.create_index("ix_payments_client_user_id", "payments", ["client_user_id"])
    op.create_index("ix_payments_transaction_reference", "payments", ["transaction_reference"])
    op.create_index("ix_payments_status", "payments", ["status"])
    op.create_index("ix_payments_order_status", "payments", ["order_id", "status"])
    op.create_index("ix_payments_client_created", "payments", ["client_user_id", "created_at"])

    op.create_table(
        "payment_status_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "payment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("payments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_role", sa.String(length=24), nullable=False),
        sa.Column("previous_status", sa.String(length=24), nullable=False),
        sa.Column("new_status", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_payment_status_history_payment_id", "payment_status_history", ["payment_id"]
    )
    op.create_index("ix_payment_status_history_order_id", "payment_status_history", ["order_id"])
    op.create_index(
        "ix_payment_status_history_created_at", "payment_status_history", ["created_at"]
    )

    op.create_table(
        "service_areas",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("state", sa.String(length=80), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=False, server_default="India"),
        sa.Column("pin_codes", sa.JSON(), nullable=False),
        sa.Column("pin_prefix", sa.String(length=6), nullable=True),
        sa.Column("center_latitude", sa.Numeric(9, 6), nullable=True),
        sa.Column("center_longitude", sa.Numeric(9, 6), nullable=True),
        sa.Column("radius_km", sa.Numeric(6, 2), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_service_areas_city", "service_areas", ["city"])
    op.create_index("ix_service_areas_is_active", "service_areas", ["is_active"])

    op.create_table(
        "location_audit_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "service_area_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("service_areas.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "actor_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_location_audit_events_action", "location_audit_events", ["action"])
    op.create_index("ix_location_audit_events_created_at", "location_audit_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("location_audit_events")
    op.drop_table("service_areas")
    op.drop_table("payment_status_history")
    op.drop_table("payments")
    op.drop_table("manual_payment_settings")

    op.drop_column("vendor_profiles", "accepts_remote")
    op.drop_column("vendor_profiles", "accepts_in_person")
    op.drop_column("vendor_profiles", "service_longitude")
    op.drop_column("vendor_profiles", "service_latitude")
    op.drop_column("vendor_profiles", "service_pin_codes")
    op.drop_column("vendor_profiles", "service_areas")
    op.drop_index("ix_vendor_profiles_service_city", table_name="vendor_profiles")
    op.drop_column("vendor_profiles", "service_city")

    op.drop_column("orders", "service_longitude")
    op.drop_column("orders", "service_latitude")
    op.drop_column("orders", "service_landmark")
    op.drop_column("orders", "service_pin_code")
    op.drop_column("orders", "service_state")
    op.drop_column("orders", "service_city")
    op.drop_column("orders", "service_area")
    op.drop_column("orders", "service_address")
    op.drop_index("ix_orders_payment_status", table_name="orders")
    op.drop_column("orders", "payment_status")
