"""Version lab incident reports.

Revision ID: c41af87d90be
Revises: b4e1d71a2c93
Create Date: 2026-12-22

"""
from alembic import op
import sqlalchemy as sa


revision = 'c41af87d90be'
down_revision = 'b4e1d71a2c93'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'lab_incident_reports_version',
        sa.Column('id', sa.Integer(), autoincrement=False, nullable=False),
        sa.Column('title', sa.String(length=200), autoincrement=False, nullable=False),
        sa.Column('incident_at', sa.DateTime(timezone=True), autoincrement=False, nullable=False),
        sa.Column('reported_at', sa.DateTime(timezone=True), autoincrement=False, nullable=False),
        sa.Column('location', sa.String(length=200), autoincrement=False, nullable=True),
        sa.Column('category_id', sa.Integer(), autoincrement=False, nullable=False),
        sa.Column('description', sa.Text(), autoincrement=False, nullable=False),
        sa.Column('severity', sa.String(length=30), autoincrement=False, nullable=False),
        sa.Column('actual_impact', sa.Text(), autoincrement=False, nullable=True),
        sa.Column('immediate_actions', sa.Text(), autoincrement=False, nullable=True),
        sa.Column('investigation_findings', sa.Text(), autoincrement=False, nullable=True),
        sa.Column('root_cause', sa.Text(), autoincrement=False, nullable=True),
        sa.Column('corrective_actions', sa.Text(), autoincrement=False, nullable=True),
        sa.Column('action_owner', sa.String(length=200), autoincrement=False, nullable=True),
        sa.Column('action_due_date', sa.Date(), autoincrement=False, nullable=True),
        sa.Column('action_completed_at', sa.DateTime(timezone=True), autoincrement=False, nullable=True),
        sa.Column('status', sa.String(length=30), autoincrement=False, nullable=False),
        sa.Column('reporter_id', sa.Integer(), autoincrement=False, nullable=True),
        sa.Column('reviewer_id', sa.Integer(), autoincrement=False, nullable=True),
        sa.Column('review_notes', sa.Text(), autoincrement=False, nullable=True),
        sa.Column('closed_at', sa.DateTime(timezone=True), autoincrement=False, nullable=True),
        sa.Column('transaction_id', sa.BigInteger(), autoincrement=False, nullable=False),
        sa.Column('end_transaction_id', sa.BigInteger(), nullable=True),
        sa.Column('operation_type', sa.SmallInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id', 'transaction_id'),
    )
    with op.batch_alter_table('lab_incident_reports_version') as batch_op:
        batch_op.create_index(
            batch_op.f('ix_lab_incident_reports_version_end_transaction_id'),
            ['end_transaction_id'], unique=False,
        )
        batch_op.create_index(
            batch_op.f('ix_lab_incident_reports_version_operation_type'),
            ['operation_type'], unique=False,
        )
        batch_op.create_index(
            batch_op.f('ix_lab_incident_reports_version_transaction_id'),
            ['transaction_id'], unique=False,
        )


def downgrade():
    with op.batch_alter_table('lab_incident_reports_version') as batch_op:
        batch_op.drop_index(batch_op.f('ix_lab_incident_reports_version_transaction_id'))
        batch_op.drop_index(batch_op.f('ix_lab_incident_reports_version_operation_type'))
        batch_op.drop_index(batch_op.f('ix_lab_incident_reports_version_end_transaction_id'))
    op.drop_table('lab_incident_reports_version')
