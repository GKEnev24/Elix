from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import IdMixin, Model, TimestampMixin, in_list, json_list, user_fk, utcnow
from .catalog import (
    AI_STATUSES,
    EMOTION_SOURCES,
    INTENSITY_MAX,
    INTENSITY_MIN,
    LOCALES,
    TAG_TYPES,
    TRIGGERS,
    VALENCE_MAX,
    VALENCE_MIN,
)
from .emotion import Emotion

# the text that is indexed and searched. "simple" because Postgres has no
# Bulgarian dictionary; the search query has to use the same expression
JOURNAL_SEARCH_SQL = "to_tsvector('simple'::regconfig, coalesce(title, '') || ' ' || body)"


class JournalEntry(IdMixin, TimestampMixin, Model):
    __tablename__ = "journal_entries"
    __table_args__ = (
        sa.CheckConstraint(in_list("locale", LOCALES), name="ck_journal_entries_locale"),
        sa.CheckConstraint(in_list("ai_status", AI_STATUSES), name="ck_journal_entries_ai_status"),
        sa.CheckConstraint(
            f"mood_score IS NULL OR mood_score BETWEEN {VALENCE_MIN} AND {VALENCE_MAX}",
            name="ck_journal_entries_mood_score",
        ),
        sa.CheckConstraint("length(body) > 0", name="ck_journal_entries_body_not_empty"),
        sa.Index("ix_journal_entries_user_occurred", "user_id", sa.text("occurred_at DESC")),
        # full-text search index, Postgres only
        sa.Index(
            "ix_journal_entries_search", sa.text(JOURNAL_SEARCH_SQL), postgresql_using="gin"
        ).ddl_if(dialect="postgresql"),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    title: Mapped[str | None] = mapped_column(sa.String(200))
    body: Mapped[str] = mapped_column(sa.Text, nullable=False)
    locale: Mapped[str] = mapped_column(sa.String(5), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utcnow, server_default=sa.func.now()
    )

    # analysis, filled when ai_status is "ok"
    ai_status: Mapped[str] = mapped_column(
        sa.String(10), nullable=False, default="none", server_default="none"
    )
    analyzed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    mood_score: Mapped[float | None] = mapped_column(sa.Float)
    reflection: Mapped[str | None] = mapped_column(sa.Text)
    # lists of short phrases in the user's language
    stress_factors: Mapped[list[str]] = json_list()
    topics: Mapped[list[str]] = json_list()
    # [{"type": "breathing", "text": "..."}]
    suggestions: Mapped[list[dict]] = json_list()
    crisis: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )

    emotions: Mapped[list[JournalEntryEmotion]] = relationship(
        back_populates="entry", cascade="all, delete-orphan", passive_deletes=True
    )
    triggers: Mapped[list[JournalEntryTrigger]] = relationship(
        back_populates="entry", cascade="all, delete-orphan", passive_deletes=True
    )
    tags: Mapped[list[JournalTag]] = relationship(
        back_populates="entry", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def ai_emotions(self) -> list[JournalEntryEmotion]:
        return [e for e in self.emotions if e.source == "ai"]

    @property
    def user_emotions(self) -> list[JournalEntryEmotion]:
        return [e for e in self.emotions if e.source == "user"]

    @property
    def shown_emotions(self) -> list[JournalEntryEmotion]:
        """The user's corrected version when there is one, otherwise the AI's."""
        return self.user_emotions or self.ai_emotions


class JournalEntryEmotion(Model):
    """One emotion of an entry. The AI's and the user's versions are kept side by side."""

    __tablename__ = "journal_entry_emotions"
    __table_args__ = (
        sa.CheckConstraint(
            f"intensity BETWEEN {INTENSITY_MIN} AND {INTENSITY_MAX}",
            name="ck_journal_entry_emotions_intensity",
        ),
        sa.CheckConstraint(
            in_list("source", EMOTION_SOURCES), name="ck_journal_entry_emotions_source"
        ),
    )

    entry_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("journal_entries.id", ondelete="CASCADE"), primary_key=True
    )
    emotion_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("emotions.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    source: Mapped[str] = mapped_column(sa.String(4), primary_key=True)
    intensity: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)

    entry: Mapped[JournalEntry] = relationship(back_populates="emotions")
    emotion: Mapped[Emotion] = relationship(lazy="joined")


class JournalEntryTrigger(Model):
    __tablename__ = "journal_entry_triggers"
    __table_args__ = (
        sa.CheckConstraint(in_list("key", TRIGGERS), name="ck_journal_entry_triggers_key"),
    )

    entry_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("journal_entries.id", ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(sa.String(20), primary_key=True)

    entry: Mapped[JournalEntry] = relationship(back_populates="triggers")


class JournalTag(Model):
    """Tags the user puts on an entry: emotion keys or activity names."""

    __tablename__ = "journal_tags"
    __table_args__ = (
        sa.CheckConstraint(in_list("tag_type", TAG_TYPES), name="ck_journal_tags_type"),
        sa.Index("ix_journal_tags_type_value", "tag_type", "value"),
    )

    entry_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("journal_entries.id", ondelete="CASCADE"), primary_key=True
    )
    tag_type: Mapped[str] = mapped_column(sa.String(10), primary_key=True)
    value: Mapped[str] = mapped_column(sa.String(60), primary_key=True)

    entry: Mapped[JournalEntry] = relationship(back_populates="tags")
