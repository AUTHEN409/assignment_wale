"""Phase 13: Add nullable writing_language column to quotation_requests and orders.

Historical records are intentionally left NULL (UNSPECIFIED) rather than arbitrarily
assigning HINDI or ENGLISH.

Revision ID: 0015_phase13_writing_language
Revises: 0014_phase12_admin_ops
Create Date: 2027-01-01
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015_phase13_writing_language"
down_revision: str | None = "0014_phase12_admin_ops"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("quotation_requests") as batch_op:
        batch_op.add_column(sa.Column("writing_language", sa.String(length=24), nullable=True))
        batch_op.create_index("ix_quotation_requests_writing_language", ["writing_language"])

    with op.batch_alter_table("orders") as batch_op:
        batch_op.add_column(sa.Column("writing_language", sa.String(length=24), nullable=True))
        batch_op.create_index("ix_orders_writing_language", ["writing_language"])


def downgrade() -> None:
    with op.batch_alter_table("orders") as batch_op:
        batch_op.drop_index("ix_orders_writing_language")
        batch_op.drop_column("writing_language")

    with op.batch_alter_table("quotation_requests") as batch_op:
        batch_op.drop_index("ix_quotation_requests_writing_language")
        batch_op.drop_column("writing_language")
