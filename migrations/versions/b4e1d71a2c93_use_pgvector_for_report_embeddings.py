"""Use pgvector for report embeddings.

Revision ID: b4e1d71a2c93
Revises: 8ce0f2a741bd
Create Date: 2026-12-22

"""
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision = 'b4e1d71a2c93'
down_revision = '8ce0f2a741bd'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')
    op.alter_column(
        'lab_incident_reports',
        'embedding',
        existing_type=sa.JSON(),
        type_=Vector(1024),
        postgresql_using='embedding::text::vector',
    )
    op.create_index(
        'ix_lab_incident_reports_embedding_hnsw',
        'lab_incident_reports',
        ['embedding'],
        postgresql_using='hnsw',
        postgresql_ops={'embedding': 'vector_cosine_ops'},
    )


def downgrade():
    op.drop_index('ix_lab_incident_reports_embedding_hnsw', table_name='lab_incident_reports')
    op.alter_column(
        'lab_incident_reports',
        'embedding',
        existing_type=Vector(1024),
        type_=sa.JSON(),
        postgresql_using='embedding::text::json',
    )
