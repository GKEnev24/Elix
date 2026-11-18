"""add experiments, school events, corrections and quick check-ins

Revision ID: 1c8b28e4d7e5
Revises: e2f54169336c
Create Date: 2026-11-18

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '1c8b28e4d7e5'
down_revision = 'e2f54169336c'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('experiments',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('action_text', sa.String(length=300), nullable=False),
    sa.Column('hypothesis', sa.String(length=300), nullable=True),
    sa.Column('target', sa.String(length=30), server_default='mood_score', nullable=False),
    sa.Column('planned_days_per_week', sa.SmallInteger(), server_default='7', nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=10), server_default='active', nullable=False),
    sa.Column('from_suggestion', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('draft', 'active', 'done', 'cancelled')", name='ck_experiments_status'),
    sa.CheckConstraint("target IN ('mood_score', 'sleep_quality', 'sleep_hours', 'school_work', 'physical_activity', 'social', 'free_time', 'stress_level')", name='ck_experiments_target'),
    sa.CheckConstraint('end_date >= start_date', name='ck_experiments_dates'),
    sa.CheckConstraint('planned_days_per_week BETWEEN 1 AND 7', name='ck_experiments_days_per_week'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('experiments', schema=None) as batch_op:
        batch_op.create_index('ix_experiments_user_status', ['user_id', 'status'], unique=False)

    op.create_table('school_events',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('note', sa.String(length=500), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('test', 'exam', 'matura', 'deadline', 'other')", name='ck_school_events_kind'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('school_events', schema=None) as batch_op:
        batch_op.create_index('ix_school_events_user_date', ['user_id', 'date'], unique=False)

    op.create_table('emotion_corrections',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('journal_entry_id', sa.Uuid(), nullable=False),
    sa.Column('ai_emotion_key', sa.String(length=60), nullable=True),
    sa.Column('user_emotion_key', sa.String(length=60), nullable=True),
    sa.Column('trigger_words', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('ai_emotion_key IS NOT NULL OR user_emotion_key IS NOT NULL', name='ck_emotion_corrections_some_key'),
    sa.ForeignKeyConstraint(['journal_entry_id'], ['journal_entries.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('emotion_corrections', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_emotion_corrections_journal_entry_id'), ['journal_entry_id'], unique=False)
        batch_op.create_index('ix_emotion_corrections_user_created', ['user_id', sa.literal_column('created_at DESC')], unique=False)

    op.create_table('experiment_days',
    sa.Column('experiment_id', sa.Uuid(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('done', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['experiment_id'], ['experiments.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('experiment_id', 'date')
    )
    with op.batch_alter_table('daily_factors', schema=None) as batch_op:
        batch_op.add_column(sa.Column('exam_period', sa.String(length=10), server_default='none', nullable=False))

    with op.batch_alter_table('mood_entries', schema=None) as batch_op:
        batch_op.add_column(sa.Column('source', sa.String(length=5), server_default='full', nullable=False))

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('pin_hash', sa.String(length=255), nullable=True))

    # check constraints on existing tables are not detected automatically
    with op.batch_alter_table('daily_factors', schema=None) as batch_op:
        batch_op.create_check_constraint(
            'ck_daily_factors_exam_period', "exam_period IN ('none', 'test', 'exam', 'matura')")
    with op.batch_alter_table('mood_entries', schema=None) as batch_op:
        batch_op.create_check_constraint('ck_mood_entries_source', "source IN ('quick', 'full')")
    with op.batch_alter_table('ai_cache', schema=None) as batch_op:
        batch_op.drop_constraint('ck_ai_cache_kind', type_='check')
        batch_op.create_check_constraint(
            'ck_ai_cache_kind',
            "kind IN ('summary_week', 'summary_month', 'recommendations', 'insights')")


def downgrade():
    op.execute("DELETE FROM ai_cache WHERE kind = 'insights'")
    with op.batch_alter_table('ai_cache', schema=None) as batch_op:
        batch_op.drop_constraint('ck_ai_cache_kind', type_='check')
        batch_op.create_check_constraint(
            'ck_ai_cache_kind', "kind IN ('summary_week', 'summary_month', 'recommendations')")
    with op.batch_alter_table('mood_entries', schema=None) as batch_op:
        batch_op.drop_constraint('ck_mood_entries_source', type_='check')
    with op.batch_alter_table('daily_factors', schema=None) as batch_op:
        batch_op.drop_constraint('ck_daily_factors_exam_period', type_='check')

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('pin_hash')

    with op.batch_alter_table('mood_entries', schema=None) as batch_op:
        batch_op.drop_column('source')

    with op.batch_alter_table('daily_factors', schema=None) as batch_op:
        batch_op.drop_column('exam_period')

    op.drop_table('experiment_days')
    with op.batch_alter_table('emotion_corrections', schema=None) as batch_op:
        batch_op.drop_index('ix_emotion_corrections_user_created')
        batch_op.drop_index(batch_op.f('ix_emotion_corrections_journal_entry_id'))

    op.drop_table('emotion_corrections')
    with op.batch_alter_table('school_events', schema=None) as batch_op:
        batch_op.drop_index('ix_school_events_user_date')

    op.drop_table('school_events')
    with op.batch_alter_table('experiments', schema=None) as batch_op:
        batch_op.drop_index('ix_experiments_user_status')

    op.drop_table('experiments')
