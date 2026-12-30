"""Phase 9 remediation: Add client refund destination & verification columns to manual_refunds.

Revision ID: 0012_phase9_recovery_refund_dest
Revises: 0011_phase9_accounting_payouts
Create Date: 2026-12-31
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012_phase9_recovery_refund_dest"
down_revision: str | None = "0011_phase9_accounting_payouts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("manual_refunds") as batch_op:
        batch_op.add_column(sa.Column("destination_type", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("destination_upi_id", sa.String(length=120), nullable=True))
        batch_op.add_column(
            sa.Column("destination_account_holder", sa.String(length=160), nullable=True)
        )
        batch_op.add_column(
            sa.Column("destination_bank_name", sa.String(length=120), nullable=True)
        )
        batch_op.add_column(
            sa.Column("destination_account_number", sa.String(length=64), nullable=True)
        )
        batch_op.add_column(
            sa.Column("destination_ifsc_code", sa.String(length=20), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "destination_ownership_confirmed",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch_op.add_column(
            sa.Column(
                "destination_verified",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch_op.add_column(
            sa.Column(
                "destination_verified_by_user_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            )
        )
        batch_op.add_column(
            sa.Column("destination_verified_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("destination_verification_note", sa.Text(), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("manual_refunds") as batch_op:
        batch_op.drop_column("destination_verification_note")
        batch_op.drop_column("destination_verified_at")
        batch_op.drop_column("destination_verified_by_user_id")
        batch_op.drop_column("destination_verified")
        batch_op.drop_column("destination_ownership_confirmed")
        batch_op.drop_column("destination_ifsc_code")
        batch_op.drop_column("destination_account_number")
        batch_op.drop_column("destination_bank_name")
        batch_op.drop_column("destination_account_holder")
        batch_op.drop_column("destination_upi_id")
        batch_op.drop_column("destination_type")
