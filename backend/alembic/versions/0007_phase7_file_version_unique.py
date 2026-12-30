"""Phase 7 remediation: add unique constraint on order file logical version identity.

Revision ID: 0007_phase7_file_version_uq
Revises: 0006_phase7_chat_files
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0007_phase7_file_version_uq"
down_revision: str | None = "0006_phase7_chat_files"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_order_files_order_cat_name_version",
        "order_file_records",
        ["order_id", "category", "original_filename", "version_number"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_order_files_order_cat_name_version",
        "order_file_records",
        type_="unique",
    )
