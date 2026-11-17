"""/api/journal and the analysis object shown with an entry."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from .common import (
    EmotionKey,
    EmotionScore,
    Locale,
    Schema,
    Suggestion,
    TriggerKey,
    UtcDateTime,
)

Title = Annotated[str, Field(max_length=120)]
Body = Annotated[str, Field(min_length=1, max_length=5000)]
Tag = Annotated[str, Field(min_length=1, max_length=40)]
AiStatus = Literal["none", "ok", "failed"]


class AnalysisOut(Schema):
    """A possible interpretation, never a diagnosis. Shape from the AI module."""

    emotions: list[EmotionScore]  # what to show: the user's version when corrected
    ai_emotions: list[EmotionScore]
    user_emotions: list[EmotionScore] | None = None
    confirmed: bool = False  # the user accepted or corrected the result
    triggers: list[TriggerKey]
    stress_factors: list[str] = []
    topics: list[str] = []
    mood_score: float
    reflection: str
    suggestions: list[Suggestion]  # empty when crisis is true
    crisis: bool = False
    disclaimer_shown: bool = True
    analyzed_at: UtcDateTime | None = None


class JournalCreateIn(Schema):
    title: Title | None = None
    body: Body
    locale: Locale | None = None  # language of the text, the page language when left out
    emotion_tags: Annotated[list[EmotionKey], Field(max_length=8)] = []
    activity_tags: Annotated[list[Tag], Field(max_length=8)] = []
    occurred_at: UtcDateTime | None = None


class JournalUpdateIn(Schema):
    title: Title | None = None
    body: Body | None = None
    emotion_tags: Annotated[list[EmotionKey], Field(max_length=8)] | None = None
    activity_tags: Annotated[list[Tag], Field(max_length=8)] | None = None
    occurred_at: UtcDateTime | None = None


class JournalOut(Schema):
    id: UUID
    title: str | None = None
    body: str
    locale: Locale
    emotion_tags: list[str] = []
    activity_tags: list[str] = []
    occurred_at: UtcDateTime
    created_at: UtcDateTime
    updated_at: UtcDateTime
    ai_status: AiStatus  # "none": no consent or not run, "failed": retry with /analyze
    analysis: AnalysisOut | None = None


class JournalListItem(Schema):
    """Shorter form for lists: an excerpt of the text and the main emotions."""

    id: UUID
    title: str | None = None
    excerpt: str
    occurred_at: UtcDateTime
    emotion_tags: list[str] = []
    activity_tags: list[str] = []
    emotions: list[EmotionScore] = []
    mood_score: float | None = None
    ai_status: AiStatus
    crisis: bool = False


class JournalListQuery(Schema):
    """Query string of GET /api/journal."""

    q: Annotated[str, Field(max_length=100)] | None = None
    date_from: date | None = Field(default=None, alias="from")
    date_to: date | None = Field(default=None, alias="to")
    emotion: EmotionKey | None = None
    activity: Tag | None = None
    cursor: str | None = None
    limit: Annotated[int, Field(ge=1, le=50)] = 20


class JournalListOut(Schema):
    items: list[JournalListItem]
    next_cursor: str | None = None


class AnalysisConfirmIn(Schema):
    """POST /api/journal/<id>/analysis/confirm.

    Leave `emotions` out to accept the AI result as it is, or send the
    corrected list.
    """

    emotions: Annotated[list[EmotionScore], Field(min_length=1, max_length=6)] | None = None
