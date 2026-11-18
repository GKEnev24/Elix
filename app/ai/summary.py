"""Week and month summaries."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from . import i18n_text
from .keys import normalize_locale
from .ollama import AIError, ChatClient, get_client
from .patterns import TEXT_SCHEMA, compute_patterns, count_emotions, count_triggers, describe_patterns
from .prompts import summary_messages
from .schemas import FactorsInput, Patterns, RawText, Summary, to_entries, to_factors


def _average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def describe_factors(factors: list[FactorsInput]) -> str:
    """Averages of the daily factors as plain lines, or "" when there are none."""
    lines = []
    sleep = _average([f.sleep_hours for f in factors if f.sleep_hours is not None])
    if sleep is not None:
        lines.append(f"average sleep: about {round(sleep)} hours a night")
    quality = _average([float(f.sleep_quality) for f in factors if f.sleep_quality is not None])
    if quality is not None:
        lines.append(f"sleep quality: {_level(quality)}")
    stress = _average([float(f.stress_level) for f in factors if f.stress_level is not None])
    if stress is not None:
        lines.append(f"self-rated stress: {_level(stress)}")
    load = _average([float(f.school_work) for f in factors if f.school_work is not None])
    if load is not None:
        lines.append(f"school workload: {_level(load)}")
    active = [f.physical_activity for f in factors if f.physical_activity]
    if factors:
        lines.append(f"days with physical activity: {len(active)} of {len(factors)}")
    return "\n".join(lines)


def _level(value: float) -> str:
    return "low" if value < 2.5 else "medium" if value < 3.5 else "high"


def _mood_word(avg_mood: float | None) -> str:
    if avg_mood is None:
        return "unknown"
    if avg_mood >= 1:
        return "mostly good"
    if avg_mood >= 0.3:
        return "more good than bad"
    if avg_mood > -0.3:
        return "mixed"
    if avg_mood > -1:
        return "more heavy than light"
    return "mostly heavy"


def _fallback_text(period: str, count: int, patterns: Patterns, top_emotions, top_triggers, locale: str) -> str:
    parts = [i18n_text.text(locale, f"summary_{period}", count=count)]
    if top_emotions:
        parts.append(
            i18n_text.text(
                locale,
                "summary_emotions",
                emotions=i18n_text.join_words(
                    locale, [i18n_text.emotion_name(locale, e.key) for e in top_emotions[:3]]
                ),
            )
        )
    if top_triggers:
        parts.append(
            i18n_text.text(
                locale,
                "summary_triggers",
                triggers=i18n_text.join_words(
                    locale, [i18n_text.trigger_name(locale, t.key) for t in top_triggers[:2]]
                ),
            )
        )
    if patterns.worst_weekday is not None:
        parts.append(
            i18n_text.text(
                locale, "summary_worst_day", day=i18n_text.weekday_name(locale, patterns.worst_weekday)
            ).capitalize()
        )
    return " ".join(parts)


def summarize(
    entries: Any,
    factors: Any,
    period: str,
    locale: str,
    client: ChatClient | None = None,
) -> Summary:
    """Short summary of a week or a month of entries.

    The caller passes the entries (and daily factors) of that period. Never raises
    because of the model: the text falls back to fixed sentences.
    """
    if period not in ("week", "month"):
        raise ValueError("period must be 'week' or 'month'")
    locale = normalize_locale(locale)
    items = to_entries(entries)
    days = to_factors(factors)

    if not items:
        return Summary(
            period=period,
            entry_count=0,
            text=i18n_text.text(locale, f"no_entries_{period}"),
            source="fallback",
        )

    moods = [e.mood_score for e in items if e.mood_score is not None]
    avg_mood = round(sum(moods) / len(moods), 2) if moods else None
    top_emotions = count_emotions(items)[:5]
    top_triggers = count_triggers(items)[:5]
    patterns = compute_patterns(items)
    # in a summary even a single mention counts
    patterns.recurring_emotions = top_emotions
    patterns.recurring_triggers = top_triggers

    facts = [f"period: last {period}", f"overall mood: {_mood_word(avg_mood)}", describe_patterns(patterns)]
    factor_lines = describe_factors(days)
    if factor_lines:
        facts.append(factor_lines)

    result = Summary(
        period=period,
        entry_count=len(items),
        avg_mood=avg_mood,
        top_emotions=top_emotions,
        top_triggers=top_triggers,
        text="",
        source="fallback",
    )
    try:
        raw = get_client(client).chat_json(
            summary_messages("\n".join(facts), period, locale), TEXT_SCHEMA
        )
        result.text = RawText.model_validate(raw).text.strip()
        result.source = "model"
    except (AIError, ValidationError):
        result.text = _fallback_text(period, len(items), patterns, top_emotions, top_triggers, locale)
    return result
