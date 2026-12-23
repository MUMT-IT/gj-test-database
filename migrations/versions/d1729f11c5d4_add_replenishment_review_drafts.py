"""add internal replenishment review drafts

Revision ID: d1729f11c5d4
Revises: c3d217ea419b
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa


revision = "d1729f11c5d4"
down_revision = "c3d217ea419b"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventory_replenishment_drafts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("proposed_quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("reason", sa.String(length=240), nullable=False),
        sa.Column("usable_quantity_snapshot", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit_snapshot", sa.String(length=32), nullable=False),
        sa.Column("min_snapshot", sa.Numeric(12, 3), nullable=True),
        sa.Column("max_snapshot", sa.Numeric(12, 3), nullable=True),
        sa.Column("orders_checked", sa.Boolean(), nullable=False),
        sa.Column("order_reference", sa.String(length=120), nullable=True),
        sa.Column("outstanding_quantity", sa.Numeric(12, 3), nullable=True),
        sa.Column("expected_delivery_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"]),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade():
    op.drop_table("inventory_replenishment_drafts")
