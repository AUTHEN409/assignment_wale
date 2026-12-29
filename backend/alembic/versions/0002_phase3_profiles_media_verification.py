"""Phase 3 client profiles, vendor profiles, media metadata, and verification audit tables.

Revision ID: 0002_phase3_profiles_media
Revises: 0001_phase2_auth_and_rbac
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_phase3_profiles_media"
down_revision: str | None = "0001_phase2_auth_and_rbac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "media_files",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "owner_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("storage_backend", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("storage_key", name="uq_media_files_storage_key"),
    )
    op.create_index("ix_media_files_owner_user_id", "media_files", ["owner_user_id"], unique=False)
    op.create_index("ix_media_files_purpose", "media_files", ["purpose"], unique=False)

    op.create_table(
        "client_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column(
            "photo_media_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("media_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("preferred_language", sa.String(length=64), nullable=True),
        sa.Column("preferred_communication_language", sa.String(length=64), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column(
            "completion_percentage", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("is_complete", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", name="uq_client_profiles_user_id"),
    )
    op.create_index("ix_client_profiles_user_id", "client_profiles", ["user_id"], unique=True)

    op.create_table(
        "vendor_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column(
            "photo_media_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("media_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("headline", sa.String(length=180), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("preferred_language", sa.String(length=64), nullable=True),
        sa.Column("total_experience_years", sa.Float(), nullable=True),
        sa.Column("experience_description", sa.Text(), nullable=True),
        sa.Column("work_history", sa.Text(), nullable=True),
        sa.Column("work_preferences", sa.JSON(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("weekly_availability", sa.JSON(), nullable=False),
        sa.Column("preferred_working_hours", sa.String(length=120), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=True),
        sa.Column("max_workload_preference", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "completion_percentage", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("is_complete", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", name="uq_vendor_profiles_user_id"),
    )
    op.create_index("ix_vendor_profiles_user_id", "vendor_profiles", ["user_id"], unique=True)
    op.create_index("ix_vendor_profiles_status", "vendor_profiles", ["status"], unique=False)

    op.create_table(
        "vendor_educations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("qualification", sa.String(length=120), nullable=False),
        sa.Column("degree_course", sa.String(length=160), nullable=False),
        sa.Column("institution", sa.String(length=200), nullable=False),
        sa.Column("field_of_study", sa.String(length=160), nullable=False),
        sa.Column("start_year", sa.Integer(), nullable=False),
        sa.Column("completion_year", sa.Integer(), nullable=True),
        sa.Column(
            "currently_studying", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_vendor_educations_vendor_profile_id",
        "vendor_educations",
        ["vendor_profile_id"],
        unique=False,
    )

    op.create_table(
        "vendor_subjects",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("subject", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "vendor_profile_id", "subject", name="uq_vendor_subjects_profile_subject"
        ),
    )
    op.create_index(
        "ix_vendor_subjects_vendor_profile_id",
        "vendor_subjects",
        ["vendor_profile_id"],
        unique=False,
    )

    op.create_table(
        "vendor_languages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("language", sa.String(length=64), nullable=False),
        sa.Column("proficiency", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "vendor_profile_id", "language", name="uq_vendor_languages_profile_language"
        ),
    )
    op.create_index(
        "ix_vendor_languages_vendor_profile_id",
        "vendor_languages",
        ["vendor_profile_id"],
        unique=False,
    )

    op.create_table(
        "vendor_portfolio_items",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column(
            "media_file_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("media_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_vendor_portfolio_items_vendor_profile_id",
        "vendor_portfolio_items",
        ["vendor_profile_id"],
        unique=False,
    )

    op.create_table(
        "vendor_samples",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sample_type", sa.String(length=32), nullable=False),
        sa.Column("language", sa.String(length=64), nullable=True),
        sa.Column("subject", sa.String(length=100), nullable=True),
        sa.Column(
            "media_file_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("media_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_vendor_samples_vendor_profile_id",
        "vendor_samples",
        ["vendor_profile_id"],
        unique=False,
    )

    op.create_table(
        "vendor_verification_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "vendor_profile_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reviewer_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_vendor_verification_logs_vendor_profile_id",
        "vendor_verification_logs",
        ["vendor_profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_vendor_verification_logs_reviewer_user_id",
        "vendor_verification_logs",
        ["reviewer_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_vendor_verification_logs_created_at",
        "vendor_verification_logs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("vendor_verification_logs")
    op.drop_table("vendor_samples")
    op.drop_table("vendor_portfolio_items")
    op.drop_table("vendor_languages")
    op.drop_table("vendor_subjects")
    op.drop_table("vendor_educations")
    op.drop_table("vendor_profiles")
    op.drop_table("client_profiles")
    op.drop_table("media_files")
