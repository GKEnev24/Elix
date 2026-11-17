"""Personalised self-care suggestions and a daily goal."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from . import i18n_text
from .analyze import clean_suggestions
from .keys import SUGGESTION_TYPES, normalize_locale
from .ollama import AIError, ChatClient, get_client
from .patterns import compute_patterns, count_emotions, count_triggers, describe_patterns
from .prompts import recommend_messages
from .schemas import RawRecommendations, Recommendations, Suggestion, to_entries, to_factors
from .summary import describe_factors

RECOMMEND_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "minItems": 5,
            "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": list(SUGGESTION_TYPES)},
                    "text": {"type": "string"},
                },
                "required": ["type", "text"],
            },
        }
    },
    "required": ["items"],
}

MIN_ITEMS = 3
MAX_VALUE_LENGTH = 200


def _get(source: Any, name: str) -> Any:
    if source is None:
        return None
    if isinstance(source, Mapping):
        return source.get(name)
    return getattr(source, name, None)


def _short(value: Any) -> str:
    if isinstance(value, (list, tuple, set)):
        value = ", ".join(str(v) for v in value)
    return str(value).strip().replace("\n", " ")[:MAX_VALUE_LENGTH]


def _facts(profile: Any, entries: list, factors: list, preferences: Any) -> str:
    patterns = compute_patterns(entries)
    patterns.recurring_emotions = count_emotions(entries)[:5]
    patterns.recurring_triggers = count_triggers(entries)[:5]
    lines = [describe_patterns(patterns)]

    factor_lines = describe_factors(factors)
    if factor_lines:
        lines.append(factor_lines)

    age_group = _get(profile, "age_group")
    if age_group:
        lines.append(f"age group: {_short(age_group)}")

    # preferences may be a mapping or an object; only these fields are read
    for name, label in (
        ("likes", "likes"),
        ("dislikes", "does not like"),
        ("preferred_types", "prefers these kinds of suggestions"),
        ("goals", "current goals"),
        ("free_time", "free time today"),
    ):
        value = _get(preferences, name)
        if value:
            lines.append(f"{label}: {_short(value)}")
    return "\n".join(line for line in lines if line)


def _fallback(entries: list, locale: str) -> list[Suggestion]:
    """A fixed, safe set picked by what the entries show most."""
    texts = i18n_text.FALLBACK_RECOMMENDATIONS[locale]
    emotions = {e.key for e in count_emotions(entries)[:3]}
    triggers = {t.key for t in count_triggers(entries)[:2]}

    order = ["breathing", "journaling_prompt", "relaxation", "habit", "goal"]
    if emotions & {"stress", "anxiety", "fear"}:
        order = ["breathing", "mindfulness", "relaxation", "habit", "goal"]
    if "school" in triggers:
        order = ["time_management", "study_break", "breathing", "habit", "goal"]
    if emotions & {"tiredness"} or "sleep" in triggers:
        order = ["habit", "relaxation", "study_break", "mindfulness", "goal"]
    return [Suggestion(type=kind, text=texts[kind]) for kind in order]


def recommend(
    profile: Any,
    recent_entries: Any,
    factors: Any,
    preferences: Any,
    locale: str,
    client: ChatClient | None = None,
) -> Recommendations:
    """Suggestions typed by the shared suggestion types, with exactly one "goal".

    When the newest entry is a crisis entry, no tips are returned and `crisis` is
    true so the support card is shown instead. Never raises because of the model.
    """
    locale = normalize_locale(locale)
    entries = to_entries(recent_entries)
    days = to_factors(factors)

    dated = [e for e in entries if e.occurred_at is not None]
    newest = max(dated, key=lambda e: e.occurred_at.timestamp()) if dated else (entries[-1] if entries else None)
    if newest is not None and newest.crisis:
        return Recommendations(items=[], crisis=True, source="fallback")

    try:
        raw = get_client(client).chat_json(
            recommend_messages(_facts(profile, entries, days, preferences), locale), RECOMMEND_SCHEMA
        )
        items = clean_suggestions(RawRecommendations.model_validate(raw).items, 8)
    except (AIError, ValidationError):
        return Recommendations(items=_fallback(entries, locale), source="fallback")

    # one suggestion per type, and never more than one goal
    unique: list[Suggestion] = []
    for item in items:
        if all(item.type != other.type for other in unique):
            unique.append(item)
    if len(unique) < MIN_ITEMS:
        return Recommendations(items=_fallback(entries, locale), source="fallback")
    if all(item.type != "goal" for item in unique):
        unique.append(
            Suggestion(type="goal", text=i18n_text.FALLBACK_RECOMMENDATIONS[locale]["goal"])
        )
    return Recommendations(items=unique[:6], source="model")
