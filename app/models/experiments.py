from __future__ import annotations

import uuid
from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import CreatedMixin, IdMixin, JSONType, Model, TimestampMixin, in_list, user_fk
from .catalog import EXPERIMENT_STATUSES, EXPERIMENT_TARGETS, SCHOOL_EVENT_KINDS


class Experiment(IdMixin, TimestampMixin, Model):
    """A small personal experiment: do something on some days and compare."""

    __tablename__ = "experiments"
    __table_args__ = (
        sa.CheckConstraint(in_list("status", EXPERIMENT_STATUSES), name="ck_experiments_status"),
        sa.CheckConstraint(in_list("target", EXPERIMENT_TARGETS), name="ck_experiments_target"),
        sa.CheckConstraint("end_date >= start_date", name="ck_experiments_dates"),
        sa.CheckConstraint(
            "planned_days_per_week BETWEEN 1 AND 7", name="ck_experiments_days_per_week"
        ),
        sa.Index("ix_experiments_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    title: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    action_text: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    hypothesis: Mapped[str | None] = mapped_column(sa.String(300))
    # "mood_score" or a numeric daily factor such as "stress_level"
    target: Mapped[str] = mapped_column(
        sa.String(30), nullable=False, default="mood_score", server_default="mood_score"
    )
    planned_days_per_week: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, default=7, server_default="7"
    )
    start_date: Mapped[date] = mapped_column(sa.Date, nullable=False)
    end_date: Mapped[date] = mapped_column(sa.Date, nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(10), nullable=False, default="active", server_default="active"
    )
    # started from one of the app's suggestions
    from_suggestion: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )

    days: Mapped[list[ExperimentDay]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExperimentDay.date",
    )


class ExperimentDay(Model):
    __tablename__ = "experiment_days"

    experiment_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("experiments.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(sa.Date, primary_key=True)
    done: Mapped[bool] = mapped_column(sa.Boolean, nullable=False)

    experiment: Mapped[Experiment] = relationship(back_populates="days")


class SchoolEvent(IdMixin, TimestampMixin, Model):
    """Tests, exams and deadlines the user adds to the calendar."""

    __tablename__ = "school_events"
    __table_args__ = (
        sa.CheckConstraint(in_list("kind", SCHOOL_EVENT_KINDS), name="ck_school_events_kind"),
        sa.Index("ix_school_events_user_date", "user_id", "date"),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    date: Mapped[date] = mapped_column(sa.Date, nullable=False)
    kind: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    title: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    note: Mapped[str | None] = mapped_column(sa.String(500))


class EmotionCorrection(IdMixin, CreatedMixin, Model):
    """One change the user made to the AI's emotions, kept as a hint for later analyses.

    ai_emotion_key alone: the user removed it. user_emotion_key alone: the user
    added it. Both: the user replaced one with the other.
    """

    __tablename__ = "emotion_corrections"
    __table_args__ = (
        sa.CheckConstraint(
            "ai_emotion_key IS NOT NULL OR user_emotion_key IS NOT NULL",
            name="ck_emotion_corrections_some_key",
        ),
        sa.Index("ix_emotion_corrections_user_created", "user_id", sa.text("created_at DESC")),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    journal_entry_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False,
        index=True,
    )
    ai_emotion_key: Mapped[str | None] = mapped_column(sa.String(60))
    user_emotion_key: Mapped[str | None] = mapped_column(sa.String(60))
    trigger_words: Mapped[list[str] | None] = mapped_column(JSONType)
