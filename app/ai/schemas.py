"""Pydantic models: what the AI functions return, what they accept, and the loose
shapes used to validate raw model output."""

from __future__ import annotations

import datetime as dt
from datetime import datetime
from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

Source = Literal["model", "fallback"]


# ---------- results ----------


class EmotionScore(BaseModel):
    key: str
    intensity: int = Field(ge=1, le=5)


class Suggestion(BaseModel):
    type: str
    text: str


class Analysis(BaseModel):
    emotions: list[EmotionScore]  # 1 to 4
    triggers: list[str]  # 1 to 3
    stress_factors: list[str] = []  # short phrases in the entry's language
    topics: list[str] = []
    mood_score: float  # -2..2, computed in code
    reflection: str
    suggestions: list[Suggestion]  # 2 to 3
    crisis: bool = False
    disclaimer_shown: bool = True


class EmotionCount(BaseModel):
    key: str
    count: int
    avg_intensity: float


class TextCount(BaseModel):
    text: str
    count: int


class KeyCount(BaseModel):
    key: str
    count: int
    avg_mood: float | None = None


class WeekdayMood(BaseModel):
    weekday: int  # 0 = Monday
    avg_mood: float
    count: int


class Patterns(BaseModel):
    entry_count: int = 0
    recurring_emotions: list[EmotionCount] = []
    recurring_triggers: list[KeyCount] = []
    recurring_topics: list[TextCount] = []
    recurring_stress_factors: list[TextCount] = []
    weekdays: list[WeekdayMood] = []
    best_weekday: int | None = None
    worst_weekday: int | None = None
    text: str | None = None  # the patterns in words, when a locale was given
    source: Source | None = None


class Comparison(BaseModel):
    previous_count: int
    mood_delta: float | None = None  # current mood minus the earlier average
    trend: Literal["improving", "worsening", "stable", "unknown"] = "unknown"
    stress_direction: Literal["up", "down", "same", "unknown"] = "unknown"
    new_emotions: list[str] = []
    new_topics: list[str] = []
    repeated_triggers: list[str] = []
    text: str
    source: Source


class Summary(BaseModel):
    period: Literal["week", "month"]
    entry_count: int
    avg_mood: float | None = None
    top_emotions: list[EmotionCount] = []
    top_triggers: list[KeyCount] = []
    text: str
    source: Source


class Recommendations(BaseModel):
    items: list[Suggestion] = []
    crisis: bool = False  # true: show the support card instead of tips
    source: Source


class ChatLog(BaseModel):
    """What the chat logged from the student's story, for charts and the journal."""

    event: str = ""
    people: list[str] = []
    emotions: list[EmotionScore] = []
    triggers: list[str] = []
    energy: int | None = Field(default=None, ge=1, le=5)


class ChatReply(BaseModel):
    text: str
    crisis: bool = False
    source: Source
    log: ChatLog | None = None  # set when this reply logged something


# ---------- inputs ----------


class CustomEmotion(BaseModel):
    """A user's own emotion, key `custom:<id>`."""

    model_config = ConfigDict(from_attributes=True, extra="ignore")

    key: str
    name: str
    valence: float = Field(ge=-2, le=2)


class EntryInput(BaseModel):
    """One journal entry as the AI functions need it.

    Built from a dict or from an ORM object; missing parts are simply empty.
    """

    model_config = ConfigDict(from_attributes=True, extra="ignore", populate_by_name=True)

    text: str = Field(default="", validation_alias=AliasChoices("text", "body"))
    occurred_at: datetime | None = Field(
        default=None, validation_alias=AliasChoices("occurred_at", "created_at")
    )
    emotions: list[EmotionScore] = []
    triggers: list[str] = []
    stress_factors: list[str] = []
    topics: list[str] = []
    mood_score: float | None = None
    crisis: bool = False


class FactorsInput(BaseModel):
    """Daily factors for one day."""

    model_config = ConfigDict(from_attributes=True, extra="ignore")

    date: dt.date | None = None
    sleep_quality: int | None = None
    sleep_hours: float | None = None
    school_work: int | None = None
    physical_activity: int | None = Field(
        default=None, validation_alias=AliasChoices("physical_activity", "physical_activity_min")
    )
    social: int | None = None
    free_time: int | None = Field(
        default=None, validation_alias=AliasChoices("free_time", "free_time_min")
    )
    stress_level: int | None = None


def to_entries(entries: Any) -> list[EntryInput]:
    return [e if isinstance(e, EntryInput) else EntryInput.model_validate(e) for e in entries or []]


def to_entry(entry: Any) -> EntryInput:
    return entry if isinstance(entry, EntryInput) else EntryInput.model_validate(entry)


def to_factors(factors: Any) -> list[FactorsInput]:
    return [f if isinstance(f, FactorsInput) else FactorsInput.model_validate(f) for f in factors or []]


# ---------- raw model output (loose on purpose) ----------


class RawEmotion(BaseModel):
    key: str
    intensity: float


class RawSuggestion(BaseModel):
    type: str
    text: str


class RawAnalysis(BaseModel):
    emotions: list[RawEmotion]
    triggers: list[str] = []
    stress_factors: list[str] = []
    topics: list[str] = []
    reflection: str
    suggestions: list[RawSuggestion] = []
    crisis: bool = False


class RawCrisisCheck(BaseModel):
    category: str


class RawText(BaseModel):
    text: str = Field(min_length=1)


class RawRecommendations(BaseModel):
    items: list[RawSuggestion]


class RawChatLog(BaseModel):
    event: str = ""
    people: list[str] = []
    emotions: list[RawEmotion] = []
    triggers: list[str] = []
    energy: float | None = None


class RawChat(BaseModel):
    reply: str = Field(min_length=1)
    crisis: bool = False
    log: RawChatLog | None = None
