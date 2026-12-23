"""track available quantity for each approved lot

Revision ID: c3d217ea419b
Revises: ab63f9d2174c
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa


revision = "c3d217ea419b"
down_revision = "ab63f9d2174c"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column("inventory_items", "reorder_level", nullable=True, existing_nullable=False)
    # Legacy accepted receipts stay at zero here: their receipt quantities are
    # already included in aggregate stock and past lot-level issues are unknown.
    op.add_column(
        "inventory_receipts",
        sa.Column("available_quantity", sa.Numeric(12, 3), nullable=False, server_default="0"),
    )
    op.alter_column("inventory_receipts", "available_quantity", server_default=None)
    op.create_check_constraint(
        "ck_inventory_receipts_available_nonnegative", "inventory_receipts", "available_quantity >= 0"
    )
    # A receipt has one positive approval posting, but can have multiple issue
    # movements linked to it. Keep the unique guard only for positive postings.
    op.drop_index("uq_inventory_movement_receipt_id", table_name="inventory_movements")
    op.create_index(
        "uq_inventory_movement_receipt_id",
        "inventory_movements",
        ["receipt_id"],
        unique=True,
        postgresql_where=sa.text("delta > 0"),
        sqlite_where=sa.text("delta > 0"),
    )


def downgrade():
    op.drop_index("uq_inventory_movement_receipt_id", table_name="inventory_movements")
    op.create_index("uq_inventory_movement_receipt_id", "inventory_movements", ["receipt_id"], unique=True)
    op.drop_constraint("ck_inventory_receipts_available_nonnegative", "inventory_receipts", type_="check")
    op.drop_column("inventory_receipts", "available_quantity")
    op.alter_column("inventory_items", "reorder_level", nullable=False, existing_nullable=True)
