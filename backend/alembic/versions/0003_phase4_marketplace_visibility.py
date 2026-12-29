"""Phase 4 marketplace public visibility settings and discovery indexes.

Revision ID: 0003_phase4_marketplace
Revises: 0002_phase3_profiles_media
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_phase4_marketplace"
down_revision: str | None = "0002_phase3_profiles_media"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "vendor_profiles",
        sa.Column(
            "is_publicly_visible",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "vendor_profiles",
        sa.Column(
            "public_sections",
            sa.JSON(),
            nullable=False,
            server_default=sa.text(
                '\'{"about": true, "education": true, "experience": true, "subjects": true, '
                '"languages": true, "work_preferences": true, "portfolio": true, '
                '"samples": true, "availability": true}\''
            ),
        ),
    )
    op.create_index(
        "ix_vendor_profiles_public_discovery",
        "vendor_profiles",
        ["is_publicly_visible", "status", "is_available"],
        unique=False,
    )
    op.create_index("ix_vendor_subjects_subject", "vendor_subjects", ["subject"], unique=False)
    op.create_index(
        "ix_vendor_languages_language", "vendor_languages", ["language"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_vendor_languages_language", table_name="vendor_languages")
    op.drop_index("ix_vendor_subjects_subject", table_name="vendor_subjects")
    op.drop_index("ix_vendor_profiles_public_discovery", table_name="vendor_profiles")
    op.drop_column("vendor_profiles", "public_sections")
    op.drop_column("vendor_profiles", "is_publicly_visible")
