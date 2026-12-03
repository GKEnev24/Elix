"""add safety plans

Revision ID: b4d2e6f8a1c3
Revises: 1c8b28e4d7e5
Create Date: 2026-12-03

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'b4d2e6f8a1c3'
down_revision = '1c8b28e4d7e5'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('safety_plans',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('warning_signs', sa.JSON(), nullable=False),
    sa.Column('coping', sa.JSON(), nullable=False),
    sa.Column('distractions', sa.JSON(), nullable=False),
    sa.Column('contacts', sa.JSON(), nullable=False),
    sa.Column('reasons', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id')
    )


def downgrade():
    op.drop_table('safety_plans')
