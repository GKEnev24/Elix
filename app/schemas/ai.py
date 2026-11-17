"""/api/ai, /api/goals and the assistant."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from .common import Locale, Period, Schema, Suggestion, SuggestionType, UtcDateTime
from .journal import AnalysisOut

GoalStatus = Literal["active", "done", "dropped"]


class AnalyzeIn(Schema):
    """POST /api/ai/analyze: analyse a text without saving it."""

    text: Annotated[str, Field(min_length=1, max_length=5000)]
    locale: Locale | None = None


class AnalyzeOut(Schema):
    analysis: AnalysisOut


class CompareOut(Schema):
    """GET /api/ai/compare?entry_id=: this entry against the earlier ones."""

    entry_id: UUID
    previous_count: int
    mood_delta: float | None = None
    trend: Literal["improving", "worsening", "stable", "unknown"]
    stress_direction: Literal["up", "down", "same", "unknown"]
    new_emotions: list[str] = []
    new_topics: list[str] = []
    repeated_triggers: list[str] = []
    text: str  # worded as "may suggest", in the user's language


class SummaryOut(Schema):
    """GET /api/ai/summary?period=week|month."""

    period: Period
    date_from: date
    date_to: date
    entry_count: int
    text: str | None  # null when there is nothing to summarise
    generated_at: UtcDateTime | None = None


class RecommendationOut(Schema):
    id: UUID
    type: SuggestionType
    text: str
    generated_at: UtcDateTime


class RecommendationsOut(Schema):
    items: list[RecommendationOut]
    crisis: bool = False  # true: show the support card instead of the items


# ---------- goals ----------


class GoalCreateIn(Schema):
    text: Annotated[str, Field(min_length=1, max_length=200)]
    type: SuggestionType = "goal"
    due_date: date | None = None


class GoalUpdateIn(Schema):
    text: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    due_date: date | None = None
    status: GoalStatus | None = None


class GoalOut(Schema):
    id: UUID
    text: str
    type: SuggestionType
    due_date: date | None = None
    status: GoalStatus
    created_at: UtcDateTime


class GoalListOut(Schema):
    items: list[GoalOut]


# ---------- assistant ----------


class ChatIn(Schema):
    conversation_id: UUID | None = None  # a new conversation when left out
    message: Annotated[str, Field(min_length=1, max_length=2000)]


class ChatMessageOut(Schema):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: UtcDateTime
    crisis: bool = False


class ChatOut(Schema):
    conversation_id: UUID
    reply: ChatMessageOut
    crisis: bool = False  # true: show the support card with 116 111 and 112
    suggestions: list[Suggestion] = []  # optional chips under the reply


class ConversationOut(Schema):
    id: UUID
    title: str | None = None
    created_at: UtcDateTime
    updated_at: UtcDateTime
    message_count: int


class ConversationListOut(Schema):
    items: list[ConversationOut]


class ConversationDetailOut(ConversationOut):
    messages: list[ChatMessageOut]
