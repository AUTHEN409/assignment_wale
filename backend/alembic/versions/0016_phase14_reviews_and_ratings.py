"""Phase 14: Verified order reviews and ratings.

Revision ID: 0016_phase14_reviews_and_ratings
Revises: 0015_phase13_writing_language
Create Date: 2027-01-01
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0016_phase14_reviews_and_ratings"
down_revision = "0015_phase13_writing_language"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "order_reviews",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("order_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("client_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("vendor_profile_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("vendor_reply", sa.Text(), nullable=True),
        sa.Column("vendor_replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_hidden", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("moderation_reason", sa.Text(), nullable=True),
        sa.Column("moderated_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_order_reviews_rating_range"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["client_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["vendor_profile_id"], ["vendor_profiles.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["moderated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("order_id", name="uq_order_reviews_order_id"),
    )
    op.create_index("ix_order_reviews_order_id", "order_reviews", ["order_id"], unique=True)
    op.create_index(
        "ix_order_reviews_client_user_id", "order_reviews", ["client_user_id"], unique=False
    )
    op.create_index(
        "ix_order_reviews_vendor_profile_id", "order_reviews", ["vendor_profile_id"], unique=False
    )
    op.create_index("ix_order_reviews_created_at", "order_reviews", ["created_at"], unique=False)
    op.create_index(
        "ix_order_reviews_vendor_hidden_created",
        "order_reviews",
        ["vendor_profile_id", "is_hidden", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_order_reviews_vendor_hidden_created", table_name="order_reviews")
    op.drop_index("ix_order_reviews_created_at", table_name="order_reviews")
    op.drop_index("ix_order_reviews_vendor_profile_id", table_name="order_reviews")
    op.drop_index("ix_order_reviews_client_user_id", table_name="order_reviews")
    op.drop_index("ix_order_reviews_order_id", table_name="order_reviews")
    op.drop_table("order_reviews")
