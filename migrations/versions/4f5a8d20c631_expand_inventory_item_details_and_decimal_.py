"""expand inventory details and support fractional quantities

Revision ID: 4f5a8d20c631
Revises: 9e23b104ac71
Create Date: 2026-12-22
"""
from alembic import op
import sqlalchemy as sa


revision = "4f5a8d20c631"
down_revision = "9e23b104ac71"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("inventory_items", sa.Column("supplier", sa.String(length=160), nullable=True))
    op.add_column("inventory_items", sa.Column("responsible_person", sa.String(length=120), nullable=True))
    op.add_column("inventory_items", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column("inventory_items", sa.Column("max_quantity", sa.Numeric(12, 3), nullable=True))
    op.add_column("inventory_items", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.alter_column("inventory_items", "reorder_level", type_=sa.Numeric(12, 3), existing_type=sa.Integer(),
                    postgresql_using="reorder_level::numeric")
    op.alter_column("inventory_stock", "quantity", type_=sa.Numeric(12, 3), existing_type=sa.Integer(),
                    postgresql_using="quantity::numeric")
    op.alter_column("inventory_movements", "delta", type_=sa.Numeric(12, 3), existing_type=sa.Integer(),
                    postgresql_using="delta::numeric")
    op.alter_column("inventory_receipts", "quantity", type_=sa.Numeric(12, 3), existing_type=sa.Integer(),
                    postgresql_using="quantity::numeric")
    op.alter_column("inventory_items", "is_active", server_default=None)


def downgrade():
    op.alter_column("inventory_receipts", "quantity", type_=sa.Integer(), existing_type=sa.Numeric(12, 3),
                    postgresql_using="round(quantity)::integer")
    op.alter_column("inventory_movements", "delta", type_=sa.Integer(), existing_type=sa.Numeric(12, 3),
                    postgresql_using="round(delta)::integer")
    op.alter_column("inventory_stock", "quantity", type_=sa.Integer(), existing_type=sa.Numeric(12, 3),
                    postgresql_using="round(quantity)::integer")
    op.alter_column("inventory_items", "reorder_level", type_=sa.Integer(), existing_type=sa.Numeric(12, 3),
                    postgresql_using="round(reorder_level)::integer")
    op.drop_column("inventory_items", "is_active")
    op.drop_column("inventory_items", "max_quantity")
    op.drop_column("inventory_items", "notes")
    op.drop_column("inventory_items", "responsible_person")
    op.drop_column("inventory_items", "supplier")
