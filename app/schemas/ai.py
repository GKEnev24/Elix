"""/api/ai, /api/goals and the assistant."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from .common import (
    EmotionScore,
    Locale,
    Period,
    Schema,
    Suggestion,
    SuggestionType,
    TriggerKey,
    UtcDateTime,
)
from .moods import Mood
from .journal import AnalysisOut

GoalStatus = Literal["active", "done", "dropped"]


class AnalyzeIn(Schema):
    """POST /api/ai/analyze: analyse a text without saving it."""

    text: Annotated[str, Field(min_length=1, max_length=5000)]
    locale: Locale | None = None


class AnalyzeOut(Schema):
    analysis: AnalysisOut


class WhatIfIn(Schema):
    """POST /api/ai/whatif: one listed reaction (option) or the user's own words (own)."""

    scenario: Annotated[str, Field(min_length=1, max_length=40)]
    option: Annotated[str, Field(min_length=1, max_length=40)] | None = None
    own: Annotated[str, Field(max_length=300)] | None = None
    locale: Locale | None = None


class WhatIfOut(Schema):
    thought: str
    emotions: list[str] = []
    consequences: str
    healthier: str
    style: Literal["helpful", "mixed", "unhelpful"] | None = None
    source: Literal["ai", "prepared"]  # prepared: written in advance (no consent or no model)
    crisis: bool = False


class TranslateIn(Schema):
    """POST /api/ai/translate: the user's own texts, shown in the page language."""

    items: Annotated[list[Annotated[str, Field(max_length=5000)]], Field(min_length=1, max_length=30)]
    target: Locale


class TranslateOut(Schema):
    items: list[str]  # same order; a text already in the target language comes back unchanged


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
    text_source: Literal["model", "template"] = "template"  # ?wording=model asks the model to reword it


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


class ChatLog(Schema):
    """What one chat reply noted from the student's story. Keys are already checked."""

    event: str = ""
    people: list[str] = []
    emotions: list[EmotionScore] = []
    triggers: list[TriggerKey] = []
    energy: Annotated[int, Field(ge=1, le=5)] | None = None


class ChatMessageOut(Schema):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: UtcDateTime
    crisis: bool = False
    log: ChatLog | None = None  # assistant messages that noted something


class ChatOut(Schema):
    conversation_id: UUID
    reply: ChatMessageOut
    crisis: bool = False  # true: show the support card with 116 111 and 112
    suggestions: list[Suggestion] = []  # optional chips under the reply
    log: ChatLog | None = None  # set only when this reply noted something


class ChatLogSaveIn(Schema):
    """POST /api/ai/chat/log: keep what the chat noted as a mood check-in.

    Send the `log` from the chat answer back, changed or not. `mood` (1-5) is
    worked out from the emotions (or the energy) when left out.
    """

    event: Annotated[str, Field(max_length=500)] = ""
    people: Annotated[list[Annotated[str, Field(max_length=60)]], Field(max_length=10)] = []
    emotions: Annotated[list[EmotionScore], Field(max_length=6)] = []
    triggers: Annotated[list[TriggerKey], Field(max_length=5)] = []
    energy: Annotated[int, Field(ge=1, le=5)] | None = None
    mood: Mood | None = None
    occurred_at: UtcDateTime | None = None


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
