"""add PO line receiving cards and receipt inspection outcomes

Revision ID: ed90bc4f1a67
Revises: 4a9dbe2c0ef1
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa


revision = "ed90bc4f1a67"
down_revision = "4a9dbe2c0ef1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventory_purchase_order_lines",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("eoffice_reference", sa.String(length=120), nullable=False),
        sa.Column("supplier", sa.String(length=160), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("ordered_quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("expected_delivery_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_inventory_purchase_order_lines_eoffice_reference",
                    "inventory_purchase_order_lines", ["eoffice_reference"])
    op.add_column("inventory_receipts", sa.Column("purchase_order_line_id", sa.Integer(), nullable=True))
    op.add_column("inventory_receipts", sa.Column("delivery_reference", sa.String(length=120), nullable=True))
    op.add_column("inventory_receipts", sa.Column("inspection_notes", sa.Text(), nullable=True))
    op.add_column("inventory_receipts", sa.Column("discrepancy_notes", sa.Text(), nullable=True))
    op.add_column("inventory_receipts", sa.Column("exception_reason", sa.String(length=240), nullable=True))
    op.add_column("inventory_receipts", sa.Column("inspection_decided_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("inventory_receipts", sa.Column("inspector_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_inventory_receipts_purchase_order_line_id", "inventory_receipts",
                          "inventory_purchase_order_lines", ["purchase_order_line_id"], ["id"])
    op.create_foreign_key("fk_inventory_receipts_inspector_id_users", "inventory_receipts", "users",
                          ["inspector_id"], ["id"])
    op.alter_column("inventory_receipts", "expiry_date", nullable=True, existing_type=sa.Date(), existing_nullable=False)
    op.add_column("inventory_movements", sa.Column("purchase_order_line_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_inventory_movements_purchase_order_line_id", "inventory_movements",
                          "inventory_purchase_order_lines", ["purchase_order_line_id"], ["id"])


def downgrade():
    op.drop_constraint("fk_inventory_movements_purchase_order_line_id", "inventory_movements", type_="foreignkey")
    op.drop_column("inventory_movements", "purchase_order_line_id")
    op.alter_column("inventory_receipts", "expiry_date", nullable=False, existing_type=sa.Date(), existing_nullable=True)
    op.drop_constraint("fk_inventory_receipts_inspector_id_users", "inventory_receipts", type_="foreignkey")
    op.drop_constraint("fk_inventory_receipts_purchase_order_line_id", "inventory_receipts", type_="foreignkey")
    op.drop_column("inventory_receipts", "inspector_id")
    op.drop_column("inventory_receipts", "inspection_decided_at")
    op.drop_column("inventory_receipts", "exception_reason")
    op.drop_column("inventory_receipts", "discrepancy_notes")
    op.drop_column("inventory_receipts", "inspection_notes")
    op.drop_column("inventory_receipts", "delivery_reference")
    op.drop_column("inventory_receipts", "purchase_order_line_id")
    op.drop_index("ix_inventory_purchase_order_lines_eoffice_reference", table_name="inventory_purchase_order_lines")
    op.drop_table("inventory_purchase_order_lines")
