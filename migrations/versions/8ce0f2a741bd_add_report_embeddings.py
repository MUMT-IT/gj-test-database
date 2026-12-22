"""Add stored incident report embeddings.

Revision ID: 8ce0f2a741bd
Revises: 7b4d81c9e2a6
Create Date: 2026-12-22

"""
from alembic import op
import sqlalchemy as sa


revision = '8ce0f2a741bd'
down_revision = '7b4d81c9e2a6'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('lab_incident_reports', sa.Column('embedding', sa.JSON(), nullable=True))
    op.add_column('lab_incident_reports', sa.Column('embedding_model', sa.String(length=100), nullable=True))
    op.add_column('lab_incident_reports', sa.Column('embedded_at', sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column('lab_incident_reports', 'embedded_at')
    op.drop_column('lab_incident_reports', 'embedding_model')
    op.drop_column('lab_incident_reports', 'embedding')
