from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import IdMixin, Model, TimestampMixin, in_list, user_fk, utcnow
from .catalog import CHECKIN_SOURCES, INTENSITY_MAX, INTENSITY_MIN, MOOD_MAX, MOOD_MIN
from .emotion import Emotion


class MoodEntry(IdMixin, TimestampMixin, Model):
    __tablename__ = "mood_entries"
    __table_args__ = (
        sa.CheckConstraint(f"mood BETWEEN {MOOD_MIN} AND {MOOD_MAX}", name="ck_mood_entries_mood"),
        sa.CheckConstraint(in_list("source", CHECKIN_SOURCES), name="ck_mood_entries_source"),
        sa.Index("ix_mood_entries_user_occurred", "user_id", sa.text("occurred_at DESC")),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    mood: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    note: Mapped[str | None] = mapped_column(sa.String(500))
    # "quick": the 10-second check-in, "full": the longer form
    source: Mapped[str] = mapped_column(
        sa.String(5), nullable=False, default="full", server_default="full"
    )
    occurred_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utcnow, server_default=sa.func.now()
    )

    emotions: Mapped[list[MoodEntryEmotion]] = relationship(
        back_populates="entry", cascade="all, delete-orphan", passive_deletes=True
    )


class MoodEntryEmotion(Model):
    __tablename__ = "mood_entry_emotions"
    __table_args__ = (
        sa.CheckConstraint(
            f"intensity BETWEEN {INTENSITY_MIN} AND {INTENSITY_MAX}",
            name="ck_mood_entry_emotions_intensity",
        ),
    )

    entry_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("mood_entries.id", ondelete="CASCADE"), primary_key=True
    )
    emotion_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("emotions.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    intensity: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)

    entry: Mapped[MoodEntry] = relationship(back_populates="emotions")
    emotion: Mapped[Emotion] = relationship(lazy="joined")
