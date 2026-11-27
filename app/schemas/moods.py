"""/api/moods and /api/emotions."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import Field

from .common import EmotionKey, EmotionScore, Schema, UtcDateTime

Mood = Annotated[int, Field(ge=1, le=5)]
Note = Annotated[str, Field(max_length=500)]
Emotions = Annotated[list[EmotionScore], Field(min_length=1, max_length=6)]


class MoodCreateIn(Schema):
    mood: Mood
    emotions: Emotions
    note: Note | None = None
    occurred_at: UtcDateTime | None = None  # now when left out


class MoodUpdateIn(Schema):
    mood: Mood | None = None
    emotions: Emotions | None = None
    note: Note | None = None
    occurred_at: UtcDateTime | None = None


class MoodOut(Schema):
    id: UUID
    mood: int
    emotions: list[EmotionScore]
    note: str | None = None
    occurred_at: UtcDateTime
    mood_score: float  # -2..2 from the emotions
    crisis: bool = False  # the note matched the crisis check


class MoodListQuery(Schema):
    """Query string of GET /api/moods."""

    date_from: date | None = Field(default=None, alias="from")
    date_to: date | None = Field(default=None, alias="to")
    emotion: EmotionKey | None = None
    cursor: str | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 30


class MoodListOut(Schema):
    items: list[MoodOut]
    next_cursor: str | None = None


class CalendarDay(Schema):
    date: date
    count: int
    avg_mood: float  # 1..5, mean of the day's mood values
    top_emotion: str | None = None
    emotions: list[str] = []  # every emotion picked that day, for highlighting days on the calendar


class MoodCalendarOut(Schema):
    """GET /api/moods/calendar?month=YYYY-MM, only days that have entries."""

    month: str
    days: list[CalendarDay]


# ---------- emotions ----------


class EmotionOut(Schema):
    key: str  # "joy" or "custom:<id>"
    id: UUID | None = None  # set for custom emotions
    name: str | None = None  # custom emotions only, built-ins are translated in the UI
    valence: int
    color: str
    is_builtin: bool


class EmotionListOut(Schema):
    items: list[EmotionOut]


class EmotionCreateIn(Schema):
    name: Annotated[str, Field(min_length=1, max_length=40)]
    valence: Annotated[int, Field(ge=-2, le=2)]
    color: Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")] | None = None


class CheckinIn(Schema):
    """POST /api/checkin: one tap. Emotions and note are optional."""

    mood: Mood
    emotions: Annotated[list[EmotionScore], Field(max_length=3)] = []
    note: Note | None = None
    occurred_at: UtcDateTime | None = None


class CheckinOut(Schema):
    entry: MoodOut
    streak_days: int  # days in a row with a check-in or entry, including this one
    today_count: int  # check-ins today, this one included
