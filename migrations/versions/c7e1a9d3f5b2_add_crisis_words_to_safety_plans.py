"""add safe and warning phrases to safety plans

Revision ID: c7e1a9d3f5b2
Revises: b4d2e6f8a1c3
Create Date: 2026-12-05

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'c7e1a9d3f5b2'
down_revision = 'b4d2e6f8a1c3'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('safety_plans') as batch:
        batch.add_column(sa.Column('safe_words', sa.JSON(), server_default='[]', nullable=False))
        batch.add_column(sa.Column('warning_words', sa.JSON(), server_default='[]', nullable=False))


def downgrade():
    with op.batch_alter_table('safety_plans') as batch:
        batch.drop_column('warning_words')
        batch.drop_column('safe_words')
