"""add purchase order headers and replenishment draft links

Revision ID: 4d921fe3a6b8
Revises: f15e2c9a7b31
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa


revision = "4d921fe3a6b8"
down_revision = "f15e2c9a7b31"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventory_purchase_orders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("eoffice_reference", sa.String(length=120), nullable=False),
        sa.Column("supplier", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("eoffice_reference"),
    )
    op.add_column("inventory_purchase_order_lines",
                  sa.Column("purchase_order_id", sa.Integer(), nullable=True))
    op.create_index("ix_inventory_purchase_order_lines_purchase_order_id",
                    "inventory_purchase_order_lines", ["purchase_order_id"])
    op.create_foreign_key("fk_inventory_purchase_order_lines_purchase_order_id",
                          "inventory_purchase_order_lines", "inventory_purchase_orders",
                          ["purchase_order_id"], ["id"])
    op.add_column("inventory_replenishment_drafts",
                  sa.Column("purchase_order_id", sa.Integer(), nullable=True))
    op.create_index("ix_inventory_replenishment_drafts_purchase_order_id",
                    "inventory_replenishment_drafts", ["purchase_order_id"])
    op.create_foreign_key("fk_inventory_replenishment_drafts_purchase_order_id",
                          "inventory_replenishment_drafts", "inventory_purchase_orders",
                          ["purchase_order_id"], ["id"])


def downgrade():
    op.drop_constraint("fk_inventory_replenishment_drafts_purchase_order_id",
                       "inventory_replenishment_drafts", type_="foreignkey")
    op.drop_index("ix_inventory_replenishment_drafts_purchase_order_id",
                  table_name="inventory_replenishment_drafts")
    op.drop_column("inventory_replenishment_drafts", "purchase_order_id")
    op.drop_constraint("fk_inventory_purchase_order_lines_purchase_order_id",
                       "inventory_purchase_order_lines", type_="foreignkey")
    op.drop_index("ix_inventory_purchase_order_lines_purchase_order_id",
                  table_name="inventory_purchase_order_lines")
    op.drop_column("inventory_purchase_order_lines", "purchase_order_id")
    op.drop_table("inventory_purchase_orders")
