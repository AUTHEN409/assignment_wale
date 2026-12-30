"""Phase 9: Double-entry accounting ledger, vendor payouts, manual refunds & financial audit.

Revision ID: 0011_phase9_accounting_payouts
Revises: 0010_phase8_quotation_service_location
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011_phase9_accounting_payouts"
down_revision: str | None = "0010_phase8_quotation_service_location"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ledger_accounts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("code", sa.String(length=120), nullable=False, unique=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("account_type", sa.String(length=24), nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ledger_accounts_code", "ledger_accounts", ["code"])
    op.create_index("ix_ledger_accounts_account_type", "ledger_accounts", ["account_type"])
    op.create_index(
        "ix_ledger_accounts_vendor_profile_id", "ledger_accounts", ["vendor_profile_id"]
    )

    op.create_table(
        "vendor_payout_accounts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("preferred_method", sa.String(length=24), nullable=False, server_default="UPI"),
        sa.Column("upi_id", sa.String(length=120), nullable=True),
        sa.Column("account_holder_name", sa.String(length=160), nullable=True),
        sa.Column("bank_name", sa.String(length=120), nullable=True),
        sa.Column("account_number", sa.String(length=64), nullable=True),
        sa.Column("ifsc_code", sa.String(length=20), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_vendor_payout_accounts_vendor_profile_id",
        "vendor_payout_accounts",
        ["vendor_profile_id"],
    )

    op.create_table(
        "vendor_payouts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("payment_method", sa.String(length=24), nullable=False),
        sa.Column("transaction_reference", sa.String(length=120), nullable=True, unique=True),
        sa.Column("payment_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="PAID"),
        sa.Column(
            "processed_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_vendor_payouts_amount_positive"),
    )
    op.create_index("ix_vendor_payouts_vendor_profile_id", "vendor_payouts", ["vendor_profile_id"])
    op.create_index(
        "ix_vendor_payouts_transaction_reference", "vendor_payouts", ["transaction_reference"]
    )
    op.create_index("ix_vendor_payouts_status", "vendor_payouts", ["status"])
    op.create_index(
        "ix_vendor_payouts_vendor_status", "vendor_payouts", ["vendor_profile_id", "status"]
    )
    op.create_index("ix_vendor_payouts_created_at", "vendor_payouts", ["created_at"])

    op.create_table(
        "manual_refunds",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "payment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("payments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("payment_method", sa.String(length=24), nullable=False, server_default="UPI"),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="REQUESTED"),
        sa.Column("transaction_reference", sa.String(length=120), nullable=True, unique=True),
        sa.Column(
            "requested_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("review_reason", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_manual_refunds_amount_positive"),
    )
    op.create_index("ix_manual_refunds_order_id", "manual_refunds", ["order_id"])
    op.create_index("ix_manual_refunds_payment_id", "manual_refunds", ["payment_id"])
    op.create_index("ix_manual_refunds_status", "manual_refunds", ["status"])
    op.create_index(
        "ix_manual_refunds_transaction_reference", "manual_refunds", ["transaction_reference"]
    )
    op.create_index("ix_manual_refunds_order_status", "manual_refunds", ["order_id", "status"])
    op.create_index("ix_manual_refunds_created_at", "manual_refunds", ["created_at"])

    op.create_table(
        "journal_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("entry_type", sa.String(length=48), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False, unique=True),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "payment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("payments.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "payout_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_payouts.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "refund_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("manual_refunds.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "reverses_entry_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("journal_entries.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_journal_entries_entry_type", "journal_entries", ["entry_type"])
    op.create_index("ix_journal_entries_idempotency_key", "journal_entries", ["idempotency_key"])
    op.create_index("ix_journal_entries_order_id", "journal_entries", ["order_id"])
    op.create_index("ix_journal_entries_payment_id", "journal_entries", ["payment_id"])
    op.create_index("ix_journal_entries_payout_id", "journal_entries", ["payout_id"])
    op.create_index("ix_journal_entries_refund_id", "journal_entries", ["refund_id"])
    op.create_index("ix_journal_entries_created_at", "journal_entries", ["created_at"])

    op.create_table(
        "ledger_lines",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "journal_entry_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("journal_entries.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "account_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("ledger_accounts.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("direction", sa.String(length=8), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_ledger_lines_amount_positive"),
    )
    op.create_index("ix_ledger_lines_journal_entry_id", "ledger_lines", ["journal_entry_id"])
    op.create_index("ix_ledger_lines_account_id", "ledger_lines", ["account_id"])
    op.create_index(
        "ix_ledger_lines_account_dir", "ledger_lines", ["account_id", "direction"]
    )

    op.create_table(
        "financial_audit_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "actor_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_role", sa.String(length=24), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "payout_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_payouts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "refund_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("manual_refunds.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_financial_audit_events_action", "financial_audit_events", ["action"])
    op.create_index(
        "ix_financial_audit_events_created_at", "financial_audit_events", ["created_at"]
    )


def downgrade() -> None:
    op.drop_table("financial_audit_events")
    op.drop_table("ledger_lines")
    op.drop_table("journal_entries")
    op.drop_table("manual_refunds")
    op.drop_table("vendor_payouts")
    op.drop_table("vendor_payout_accounts")
    op.drop_table("ledger_accounts")
