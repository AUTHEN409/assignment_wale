"""Phase 8 remediation: persist per-order admin service-area exception approval.

Revision ID: 0009_phase8_area_exception
Revises: 0008_phase8_manual_pay_loc
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009_phase8_area_exception"
down_revision: str | None = "0008_phase8_manual_pay_loc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column(
            "service_area_exception_approved",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "orders",
        sa.Column(
            "service_area_exception_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "orders",
        sa.Column("service_area_exception_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("service_area_exception_reason", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("orders", "service_area_exception_reason")
    op.drop_column("orders", "service_area_exception_at")
    op.drop_column("orders", "service_area_exception_by_user_id")
    op.drop_column("orders", "service_area_exception_approved")
