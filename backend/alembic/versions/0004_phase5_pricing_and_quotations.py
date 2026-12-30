"""Phase 5 pricing engine, service categories, platform policies, and quotation tables.

Revision ID: 0004_phase5_pricing
Revises: 0003_phase4_marketplace
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_phase5_pricing"
down_revision: str | None = "0003_phase4_marketplace"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "service_categories",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("default_pricing_model", sa.String(length=32), nullable=False),
        sa.Column("allowed_pricing_models", sa.JSON(), nullable=False),
        sa.Column("pricing_unit", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("slug", name="uq_service_categories_slug"),
        sa.UniqueConstraint("name", name="uq_service_categories_name"),
    )
    op.create_index("ix_service_categories_slug", "service_categories", ["slug"], unique=True)
    op.create_index(
        "ix_service_categories_is_active", "service_categories", ["is_active"], unique=False
    )

    op.create_table(
        "platform_pricing_policies",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("policy_scope", sa.String(length=40), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("min_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("max_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("commission_rate_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("max_urgency_surcharge_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("max_complexity_surcharge_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("max_discount_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("enabled_pricing_models", sa.JSON(), nullable=False),
        sa.Column("default_quote_validity_hours", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "updated_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("policy_scope", name="uq_platform_pricing_policies_scope"),
        sa.CheckConstraint("min_price >= 0", name="ck_platform_policy_min_price_nonneg"),
        sa.CheckConstraint("max_price >= min_price", name="ck_platform_policy_max_gte_min"),
        sa.CheckConstraint(
            "commission_rate_pct >= 0 AND commission_rate_pct <= 50",
            name="ck_platform_policy_commission_bounds",
        ),
    )
    op.create_index(
        "ix_platform_pricing_policies_policy_scope",
        "platform_pricing_policies",
        ["policy_scope"],
        unique=True,
    )

    op.create_table(
        "pricing_audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "actor_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("previous_values", sa.JSON(), nullable=True),
        sa.Column("new_values", sa.JSON(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_pricing_audit_logs_actor_user_id",
        "pricing_audit_logs",
        ["actor_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_pricing_audit_logs_entity_type",
        "pricing_audit_logs",
        ["entity_type"],
        unique=False,
    )
    op.create_index(
        "ix_pricing_audit_logs_created_at", "pricing_audit_logs", ["created_at"], unique=False
    )

    op.create_table(
        "vendor_service_pricings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "service_category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("service_categories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("subject", sa.String(length=100), nullable=True),
        sa.Column("work_mode", sa.String(length=24), nullable=False),
        sa.Column("pricing_model", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("base_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("rate_per_unit", sa.Numeric(12, 2), nullable=False),
        sa.Column("minimum_order_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("complexity_surcharges", sa.JSON(), nullable=False),
        sa.Column("urgency_surcharges", sa.JSON(), nullable=False),
        sa.Column("custom_pricing_notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "vendor_profile_id",
            "service_category_id",
            "work_mode",
            name="uq_vendor_service_pricing_profile_cat_mode",
        ),
        sa.CheckConstraint("base_price >= 0", name="ck_vendor_pricing_base_nonneg"),
        sa.CheckConstraint("rate_per_unit >= 0", name="ck_vendor_pricing_rate_nonneg"),
        sa.CheckConstraint("minimum_order_amount >= 0", name="ck_vendor_pricing_min_order_nonneg"),
    )
    op.create_index(
        "ix_vendor_service_pricings_vendor_profile_id",
        "vendor_service_pricings",
        ["vendor_profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_vendor_service_pricings_service_category_id",
        "vendor_service_pricings",
        ["service_category_id"],
        unique=False,
    )
    op.create_index(
        "ix_vendor_service_pricing_lookup",
        "vendor_service_pricings",
        ["vendor_profile_id", "is_active"],
        unique=False,
    )

    op.create_table(
        "quotation_requests",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "client_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "vendor_service_pricing_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_service_pricings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "service_category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("service_categories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("subject", sa.String(length=100), nullable=True),
        sa.Column("work_mode", sa.String(length=24), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("word_count", sa.Integer(), nullable=True),
        sa.Column("estimated_hours", sa.Numeric(7, 2), nullable=True),
        sa.Column("complexity_level", sa.String(length=24), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("additional_instructions", sa.Text(), nullable=True),
        sa.Column("estimated_snapshot", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("accepted_quote_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("idempotency_key", name="uq_quotation_requests_idempotency_key"),
    )
    op.create_index(
        "ix_quotation_requests_client_user_id",
        "quotation_requests",
        ["client_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_quotation_requests_vendor_profile_id",
        "quotation_requests",
        ["vendor_profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_quotation_requests_service_category_id",
        "quotation_requests",
        ["service_category_id"],
        unique=False,
    )
    op.create_index("ix_quotation_requests_status", "quotation_requests", ["status"], unique=False)
    op.create_index(
        "ix_quotation_requests_client_status",
        "quotation_requests",
        ["client_user_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_quotation_requests_vendor_status",
        "quotation_requests",
        ["vendor_profile_id", "status"],
        unique=False,
    )

    op.create_table(
        "quotations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "quotation_request_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("quotation_requests.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("pricing_model", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("base_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("quantity_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("complexity_charge", sa.Numeric(12, 2), nullable=False),
        sa.Column("urgency_charge", sa.Numeric(12, 2), nullable=False),
        sa.Column("additional_charge", sa.Numeric(12, 2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("subtotal_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("platform_commission_rate_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("platform_commission_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("writer_expected_earnings", sa.Numeric(12, 2), nullable=False),
        sa.Column("client_total_payable", sa.Numeric(12, 2), nullable=False),
        sa.Column("breakdown_notes", sa.Text(), nullable=True),
        sa.Column("pricing_snapshot", sa.JSON(), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "quotation_request_id", "version_number", name="uq_quotations_request_version"
        ),
        sa.CheckConstraint("client_total_payable >= 0", name="ck_quotations_total_nonneg"),
        sa.CheckConstraint("writer_expected_earnings >= 0", name="ck_quotations_earnings_nonneg"),
    )
    op.create_index(
        "ix_quotations_quotation_request_id", "quotations", ["quotation_request_id"], unique=False
    )
    op.create_index(
        "ix_quotations_vendor_profile_id", "quotations", ["vendor_profile_id"], unique=False
    )
    op.create_index("ix_quotations_status", "quotations", ["status"], unique=False)
    op.create_index(
        "ix_quotations_status_valid_until", "quotations", ["status", "valid_until"], unique=False
    )

    op.create_table(
        "quotation_status_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "quotation_request_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("quotation_requests.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "quotation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("quotations.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "actor_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_quotation_status_history_quotation_request_id",
        "quotation_status_history",
        ["quotation_request_id"],
        unique=False,
    )
    op.create_index(
        "ix_quotation_status_history_created_at",
        "quotation_status_history",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("quotation_status_history")
    op.drop_table("quotations")
    op.drop_table("quotation_requests")
    op.drop_table("vendor_service_pricings")
    op.drop_table("pricing_audit_logs")
    op.drop_table("platform_pricing_policies")
    op.drop_table("service_categories")
