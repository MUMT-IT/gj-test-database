"""add unit cost to inventory receipts

Revision ID: f15e2c9a7b31
Revises: ed90bc4f1a67
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa


revision = "f15e2c9a7b31"
down_revision = "ed90bc4f1a67"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("inventory_receipts", sa.Column("unit_cost", sa.Numeric(12, 3), nullable=True))


def downgrade():
    op.drop_column("inventory_receipts", "unit_cost")
