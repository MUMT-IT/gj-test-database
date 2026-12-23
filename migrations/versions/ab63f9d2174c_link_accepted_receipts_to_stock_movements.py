"""link accepted receipts to their stock movements

Revision ID: ab63f9d2174c
Revises: 4f5a8d20c631
Create Date: 2026-12-22
"""
from alembic import op
import sqlalchemy as sa


revision = "ab63f9d2174c"
down_revision = "4f5a8d20c631"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("inventory_receipts", sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("inventory_receipts", sa.Column("reviewer_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_inventory_receipts_reviewer_id_users", "inventory_receipts", "users",
                          ["reviewer_id"], ["id"])
    op.add_column("inventory_movements", sa.Column("receipt_id", sa.Integer(), nullable=True))
    op.add_column("inventory_movements", sa.Column("lot_number", sa.String(length=100), nullable=True))
    op.add_column("inventory_movements", sa.Column("expiry_date", sa.Date(), nullable=True))
    op.create_foreign_key("fk_inventory_movements_receipt_id_inventory_receipts", "inventory_movements",
                          "inventory_receipts", ["receipt_id"], ["id"])
    op.create_index("uq_inventory_movement_receipt_id", "inventory_movements", ["receipt_id"], unique=True)


def downgrade():
    op.drop_index("uq_inventory_movement_receipt_id", table_name="inventory_movements")
    op.drop_constraint("fk_inventory_movements_receipt_id_inventory_receipts", "inventory_movements", type_="foreignkey")
    op.drop_column("inventory_movements", "expiry_date")
    op.drop_column("inventory_movements", "lot_number")
    op.drop_column("inventory_movements", "receipt_id")
    op.drop_constraint("fk_inventory_receipts_reviewer_id_users", "inventory_receipts", type_="foreignkey")
    op.drop_column("inventory_receipts", "reviewer_id")
    op.drop_column("inventory_receipts", "accepted_at")
