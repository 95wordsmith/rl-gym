"""client projects and their batches

Revision ID: 0009_client_projects
Revises: 0008_sft_model_reviews
Create Date: 2026-12-29 22:30:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '0009_client_projects'
down_revision = '0008_sft_model_reviews'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('client_projects',
    sa.Column('id', sa.String(length=26), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('client', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('created_by', sa.String(length=26), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_client_projects'))
    )
    op.create_table('client_batches',
    sa.Column('id', sa.String(length=26), nullable=False),
    sa.Column('project_id', sa.String(length=26), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('kind', sa.String(length=8), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('created_by', sa.String(length=26), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['client_projects.id'], name=op.f('fk_client_batches_project_id_client_projects'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_client_batches'))
    )
    with op.batch_alter_table('client_batches', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_client_batches_project_id'), ['project_id'], unique=False)

    op.create_table('client_batch_items',
    sa.Column('id', sa.String(length=26), nullable=False),
    sa.Column('batch_id', sa.String(length=26), nullable=False),
    sa.Column('ref_id', sa.String(length=120), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('added_by', sa.String(length=26), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['batch_id'], ['client_batches.id'], name=op.f('fk_client_batch_items_batch_id_client_batches'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_client_batch_items')),
    sa.UniqueConstraint('batch_id', 'ref_id', name='uq_client_batch_items_batch_ref')
    )
    with op.batch_alter_table('client_batch_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_client_batch_items_batch_id'), ['batch_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_client_batch_items_ref_id'), ['ref_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('client_batch_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_client_batch_items_ref_id'))
        batch_op.drop_index(batch_op.f('ix_client_batch_items_batch_id'))

    op.drop_table('client_batch_items')
    with op.batch_alter_table('client_batches', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_client_batches_project_id'))

    op.drop_table('client_batches')
    op.drop_table('client_projects')
