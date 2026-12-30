"""Phase 8 integration fix: QuotationRequest service-location snapshot & Order.service_area_id.

Revision ID: 0010_phase8_quotation_service_location
Revises: 0009_phase8_area_exception
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010_phase8_quotation_service_location"
down_revision: str | None = "0009_phase8_area_exception"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("quotation_requests", sa.Column("service_address", sa.Text(), nullable=True))
    op.add_column(
        "quotation_requests",
        sa.Column(
            "service_area_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("service_areas.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_quotation_requests_service_area_id",
        "quotation_requests",
        ["service_area_id"],
    )
    op.add_column(
        "quotation_requests",
        sa.Column("service_city", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "quotation_requests",
        sa.Column("service_state", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "quotation_requests",
        sa.Column("service_pin_code", sa.String(length=12), nullable=True),
    )
    op.add_column(
        "quotation_requests",
        sa.Column("service_landmark", sa.String(length=160), nullable=True),
    )
    op.add_column(
        "quotation_requests",
        sa.Column("service_latitude", sa.Numeric(9, 6), nullable=True),
    )
    op.add_column(
        "quotation_requests",
        sa.Column("service_longitude", sa.Numeric(9, 6), nullable=True),
    )

    op.add_column(
        "orders",
        sa.Column(
            "service_area_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("service_areas.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_orders_service_area_id", "orders", ["service_area_id"])


def downgrade() -> None:
    op.drop_index("ix_orders_service_area_id", table_name="orders")
    op.drop_column("orders", "service_area_id")

    op.drop_column("quotation_requests", "service_longitude")
    op.drop_column("quotation_requests", "service_latitude")
    op.drop_column("quotation_requests", "service_landmark")
    op.drop_column("quotation_requests", "service_pin_code")
    op.drop_column("quotation_requests", "service_state")
    op.drop_column("quotation_requests", "service_city")
    op.drop_index("ix_quotation_requests_service_area_id", table_name="quotation_requests")
    op.drop_column("quotation_requests", "service_area_id")
    op.drop_column("quotation_requests", "service_address")
