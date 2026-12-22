"""Normalize lab incident report categories.

Revision ID: 7b4d81c9e2a6
Revises: da63f0218b47
Create Date: 2026-12-22

"""
from alembic import op
import sqlalchemy as sa


revision = '7b4d81c9e2a6'
down_revision = 'da63f0218b47'
branch_labels = None
depends_on = None


DEFAULT_CATEGORIES = [
    'Specimen collection, labeling, transport, or storage',
    'Equipment or instrument',
    'Quality control or test method',
    'Result entry or reporting',
    'Biosafety or exposure',
    'IT or system outage',
    'Near miss',
    'Other',
]


def upgrade():
    op.create_table(
        'lab_incident_categories',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )

    bind = op.get_bind()
    reports = sa.Table('lab_incident_reports', sa.MetaData(), autoload_with=bind)
    categories = sa.Table('lab_incident_categories', sa.MetaData(), autoload_with=bind)
    names = set(DEFAULT_CATEGORIES)
    names.update(name for (name,) in bind.execute(sa.select(reports.c.category).distinct()) if name)
    category_ids = {}
    for name in sorted(names):
        result = bind.execute(categories.insert().values(name=name))
        category_ids[name] = result.inserted_primary_key[0]

    op.add_column('lab_incident_reports', sa.Column('category_id', sa.Integer(), nullable=True))
    reports = sa.Table('lab_incident_reports', sa.MetaData(), autoload_with=bind)
    for name, category_id in category_ids.items():
        bind.execute(
            reports.update().where(reports.c.category == name).values(category_id=category_id)
        )

    with op.batch_alter_table('lab_incident_reports') as batch_op:
        batch_op.alter_column('category_id', existing_type=sa.Integer(), nullable=False)
        batch_op.create_foreign_key(
            'fk_lab_incident_reports_category_id', 'lab_incident_categories', ['category_id'], ['id']
        )
        batch_op.drop_column('category')


def downgrade():
    op.add_column('lab_incident_reports', sa.Column('category', sa.String(length=100), nullable=True))
    bind = op.get_bind()
    reports = sa.Table('lab_incident_reports', sa.MetaData(), autoload_with=bind)
    categories = sa.Table('lab_incident_categories', sa.MetaData(), autoload_with=bind)
    for category_id, name in bind.execute(sa.select(categories.c.id, categories.c.name)):
        bind.execute(
            reports.update().where(reports.c.category_id == category_id).values(category=name[:100])
        )

    with op.batch_alter_table('lab_incident_reports') as batch_op:
        batch_op.alter_column('category', existing_type=sa.String(length=100), nullable=False)
        batch_op.drop_constraint('fk_lab_incident_reports_category_id', type_='foreignkey')
        batch_op.drop_column('category_id')
    op.drop_table('lab_incident_categories')
