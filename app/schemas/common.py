"""Pieces shared by the request and response models of every area."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, PlainSerializer

from app.models.catalog import (
    SUGGESTION_TYPES,
    TRIGGERS,
    is_builtin_emotion,
    is_custom_emotion,
)

Locale = Literal["bg", "en"]
Period = Literal["week", "month"]
StatsPeriod = Literal["day", "week", "month"]


class Schema(BaseModel):
    """Base for everything: unknown fields are refused, text is trimmed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, from_attributes=True)


def _utc(value: datetime) -> datetime:
    # a time without an offset is taken as UTC
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return _utc(value).isoformat().replace("+00:00", "Z")


# ISO 8601 in, always UTC with a trailing Z out
UtcDateTime = Annotated[datetime, AfterValidator(_utc), PlainSerializer(_iso, return_type=str)]


def _emotion_key(value: str) -> str:
    if not (is_builtin_emotion(value) or is_custom_emotion(value)):
        raise ValueError("unknown emotion key")
    return value


def _trigger_key(value: str) -> str:
    if value not in TRIGGERS:
        raise ValueError("unknown trigger key")
    return value


def _suggestion_type(value: str) -> str:
    if value not in SUGGESTION_TYPES:
        raise ValueError("unknown suggestion type")
    return value


# a built-in key such as "stress" or a user's own "custom:<id>"
EmotionKey = Annotated[str, AfterValidator(_emotion_key)]
TriggerKey = Annotated[str, AfterValidator(_trigger_key)]
SuggestionType = Annotated[str, AfterValidator(_suggestion_type)]
Intensity = Annotated[int, Field(ge=1, le=5)]
Scale = Annotated[int, Field(ge=1, le=5)]


class EmotionScore(Schema):
    key: EmotionKey
    intensity: Intensity


class Suggestion(Schema):
    type: SuggestionType
    text: str


class ErrorOut(Schema):
    """Body of every failed request."""

    error: str  # short code, e.g. "invalid_input", "login_required"
    message: str  # text in the request's language
    fields: dict[str, str] | None = None  # field name -> problem, for invalid_input


class OkOut(Schema):
    ok: bool = True
