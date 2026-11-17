"""add ai cache and planner setting

Revision ID: 5cf3bc98b874
Revises: 3945214443a2
Create Date: 2026-11-17

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '5cf3bc98b874'
down_revision = '3945214443a2'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('ai_cache',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('locale', sa.String(length=5), nullable=False),
    sa.Column('input_hash', sa.String(length=64), nullable=False),
    sa.Column('result', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('summary_week', 'summary_month', 'recommendations')", name='ck_ai_cache_kind'),
    sa.CheckConstraint("locale IN ('bg', 'en')", name='ck_ai_cache_locale'),
    sa.CheckConstraint("source IN ('model', 'fallback')", name='ck_ai_cache_source'),
    sa.CheckConstraint('length(input_hash) = 64', name='ck_ai_cache_input_hash'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'kind', 'locale', name='uq_ai_cache_user_kind_locale')
    )
    # data sits on an SSD: random reads cost little, so the planner should use
    # the child-table indexes for a month of entries instead of scanning
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DO $$ BEGIN EXECUTE format("
            "'ALTER DATABASE %I SET random_page_cost = 1.1', current_database()); END $$"
        )


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DO $$ BEGIN EXECUTE format("
            "'ALTER DATABASE %I RESET random_page_cost', current_database()); END $$"
        )
    op.drop_table('ai_cache')
