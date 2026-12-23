"""add one-time replenishment draft decisions

Revision ID: 4a9dbe2c0ef1
Revises: d1729f11c5d4
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa


revision = "4a9dbe2c0ef1"
down_revision = "d1729f11c5d4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventory_replenishment_decisions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("draft_id", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=240), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("order_info_updated", sa.Boolean(), nullable=False),
        sa.Column("updated_order_reference", sa.String(length=120), nullable=True),
        sa.Column("updated_outstanding_quantity", sa.Numeric(12, 3), nullable=True),
        sa.Column("updated_expected_delivery_date", sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(["draft_id"], ["inventory_replenishment_drafts.id"]),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("draft_id"),
    )


def downgrade():
    op.drop_table("inventory_replenishment_decisions")
