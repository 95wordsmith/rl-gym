"""sft model reviews

Revision ID: 0008_sft_model_reviews
Revises: 0007_sft_drafts
Create Date: 2026-12-29 10:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0008_sft_model_reviews'
down_revision = '0007_sft_drafts'
branch_labels = None
depends_on = None


def _json() -> sa.types.TypeEngine:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql')


def upgrade() -> None:
    op.create_table('sft_model_reviews',
    sa.Column('id', sa.String(length=26), nullable=False),
    sa.Column('trajectory_id', sa.String(length=26), nullable=False),
    sa.Column('project_id', sa.String(length=26), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('basis', sa.String(length=64), nullable=False),
    sa.Column('requested_by', sa.String(length=26), nullable=True),
    sa.Column('model_id', sa.String(length=26), nullable=True),
    sa.Column('model_name', sa.String(length=200), nullable=False),
    sa.Column('model_label', sa.String(length=300), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('recommendation', sa.String(length=12), nullable=True),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.Column('scores', _json(), nullable=False),
    sa.Column('findings', _json(), nullable=False),
    sa.Column('error', _json(), nullable=True),
    sa.Column('usage', _json(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('deadline_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['trajectory_id'], ['sft_trajectories.id'], name=op.f('fk_sft_model_reviews_trajectory_id_sft_trajectories'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sft_model_reviews'))
    )
    with op.batch_alter_table('sft_model_reviews', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_sft_model_reviews_project_id'), ['project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_sft_model_reviews_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_sft_model_reviews_trajectory_id'), ['trajectory_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('sft_model_reviews', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_sft_model_reviews_trajectory_id'))
        batch_op.drop_index(batch_op.f('ix_sft_model_reviews_status'))
        batch_op.drop_index(batch_op.f('ix_sft_model_reviews_project_id'))

    op.drop_table('sft_model_reviews')
