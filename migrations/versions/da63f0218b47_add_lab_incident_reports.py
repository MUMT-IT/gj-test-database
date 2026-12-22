"""Add lab incident reports.

Revision ID: da63f0218b47
Revises: 8115adcf6ce0, c60f3c12a99f, 36e86c2fc969
Create Date: 2026-12-22

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'da63f0218b47'
down_revision = ('8115adcf6ce0', 'c60f3c12a99f', '36e86c2fc969')
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'lab_incident_reports',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('incident_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('reported_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('location', sa.String(length=200), nullable=True),
        sa.Column('category', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('severity', sa.String(length=30), nullable=False, server_default='Low'),
        sa.Column('actual_impact', sa.Text(), nullable=True),
        sa.Column('immediate_actions', sa.Text(), nullable=True),
        sa.Column('investigation_findings', sa.Text(), nullable=True),
        sa.Column('root_cause', sa.Text(), nullable=True),
        sa.Column('corrective_actions', sa.Text(), nullable=True),
        sa.Column('action_owner', sa.String(length=200), nullable=True),
        sa.Column('action_due_date', sa.Date(), nullable=True),
        sa.Column('action_completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='Reported'),
        sa.Column('reporter_id', sa.Integer(), nullable=True),
        sa.Column('reviewer_id', sa.Integer(), nullable=True),
        sa.Column('review_notes', sa.Text(), nullable=True),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['reporter_id'], ['users.id']),
        sa.ForeignKeyConstraint(['reviewer_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade():
    op.drop_table('lab_incident_reports')
