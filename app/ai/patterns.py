"""Recurring emotions, topics, stress factors and weekday patterns.

The numbers are plain code; the model only puts them into words.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from pydantic import ValidationError

from . import i18n_text
from .keys import normalize_locale
from .ollama import AIError, ChatClient, get_client
from .prompts import patterns_messages
from .schemas import (
    EmotionCount,
    EntryInput,
    KeyCount,
    Patterns,
    RawText,
    TextCount,
    WeekdayMood,
    to_entries,
)

TEXT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
}

MIN_ENTRIES = 3  # fewer than this is not a pattern
TOP = 5


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 2)


def count_emotions(entries: list[EntryInput]) -> list[EmotionCount]:
    intensities: dict[str, list[int]] = defaultdict(list)
    for entry in entries:
        for emotion in entry.emotions:
            intensities[emotion.key].append(emotion.intensity)
    counted = [
        EmotionCount(key=key, count=len(values), avg_intensity=_mean([float(v) for v in values]))
        for key, values in intensities.items()
    ]
    return sorted(counted, key=lambda e: (-e.count, -e.avg_intensity, e.key))


def count_triggers(entries: list[EntryInput]) -> list[KeyCount]:
    moods: dict[str, list[float]] = defaultdict(list)
    counts: dict[str, int] = defaultdict(int)
    for entry in entries:
        for key in set(entry.triggers):
            counts[key] += 1
            if entry.mood_score is not None:
                moods[key].append(entry.mood_score)
    counted = [
        KeyCount(key=key, count=count, avg_mood=_mean(moods[key]) if moods[key] else None)
        for key, count in counts.items()
    ]
    return sorted(counted, key=lambda t: (-t.count, t.key))


def count_phrases(lists: list[list[str]]) -> list[TextCount]:
    """Count free-text phrases, ignoring case; keeps the first spelling seen."""
    counts: dict[str, int] = defaultdict(int)
    spelling: dict[str, str] = {}
    for phrases in lists:
        for phrase in {p.strip().lower(): p.strip() for p in phrases if p.strip()}.values():
            key = phrase.lower()
            counts[key] += 1
            spelling.setdefault(key, phrase)
    counted = [TextCount(text=spelling[key], count=count) for key, count in counts.items()]
    return sorted(counted, key=lambda p: (-p.count, p.text.lower()))


def weekday_moods(entries: list[EntryInput]) -> list[WeekdayMood]:
    moods: dict[int, list[float]] = defaultdict(list)
    for entry in entries:
        if entry.occurred_at is not None and entry.mood_score is not None:
            moods[entry.occurred_at.weekday()].append(entry.mood_score)
    return [
        WeekdayMood(weekday=day, avg_mood=_mean(values), count=len(values))
        for day, values in sorted(moods.items())
    ]


def describe_patterns(patterns: Patterns) -> str:
    """The counted facts as plain lines for a prompt. English keys, no entry text."""
    lines = [f"entries: {patterns.entry_count}"]
    if patterns.recurring_emotions:
        lines.append(
            "emotions: "
            + ", ".join(
                f"{e.key} ({e.count} times, typical strength {round(e.avg_intensity)}/5)"
                for e in patterns.recurring_emotions
            )
        )
    if patterns.recurring_triggers:
        lines.append(
            "areas of life: "
            + ", ".join(f"{t.key} ({t.count} times)" for t in patterns.recurring_triggers)
        )
    if patterns.recurring_stress_factors:
        lines.append(
            "what causes pressure: "
            + ", ".join(f"{s.text} ({s.count} times)" for s in patterns.recurring_stress_factors)
        )
    if patterns.recurring_topics:
        lines.append(
            "topics: " + ", ".join(f"{t.text} ({t.count} times)" for t in patterns.recurring_topics)
        )
    names = i18n_text.WEEKDAY_NAMES["en"]
    if patterns.best_weekday is not None:
        lines.append(f"day of the week with the best mood: {names[patterns.best_weekday]}")
    if patterns.worst_weekday is not None:
        lines.append(f"day of the week with the lowest mood: {names[patterns.worst_weekday]}")
    return "\n".join(lines)


def fallback_text(patterns: Patterns, locale: str) -> str:
    """The same patterns in fixed sentences, for when the model is not available."""
    if patterns.entry_count < MIN_ENTRIES or not patterns.recurring_emotions:
        return i18n_text.text(locale, "patterns_none")
    parts = [
        i18n_text.text(
            locale,
            "summary_emotions",
            emotions=i18n_text.join_words(
                locale, [i18n_text.emotion_name(locale, e.key) for e in patterns.recurring_emotions[:3]]
            ),
        )
    ]
    if patterns.recurring_triggers:
        parts.append(
            i18n_text.text(
                locale,
                "summary_triggers",
                triggers=i18n_text.join_words(
                    locale,
                    [i18n_text.trigger_name(locale, t.key) for t in patterns.recurring_triggers[:2]],
                ),
            )
        )
    if patterns.best_weekday is not None:
        parts.append(
            i18n_text.text(
                locale, "summary_best_day", day=i18n_text.weekday_name(locale, patterns.best_weekday)
            ).capitalize()
        )
    if patterns.worst_weekday is not None:
        parts.append(
            i18n_text.text(
                locale, "summary_worst_day", day=i18n_text.weekday_name(locale, patterns.worst_weekday)
            ).capitalize()
        )
    return " ".join(parts)


def compute_patterns(entries: Any) -> Patterns:
    """The numbers only, no model call."""
    items = to_entries(entries)
    weekdays = weekday_moods(items)
    best = worst = None
    # a best and a worst day only mean something with a few days to compare
    if len(weekdays) >= 3:
        best = max(weekdays, key=lambda d: d.avg_mood).weekday
        worst = min(weekdays, key=lambda d: d.avg_mood).weekday
        if best == worst:
            best = worst = None

    def repeated(counted: list) -> list:
        return [c for c in counted if c.count >= 2][:TOP]

    return Patterns(
        entry_count=len(items),
        recurring_emotions=repeated(count_emotions(items)),
        recurring_triggers=repeated(count_triggers(items)),
        recurring_topics=repeated(count_phrases([e.topics for e in items])),
        recurring_stress_factors=repeated(count_phrases([e.stress_factors for e in items])),
        weekdays=weekdays,
        best_weekday=best,
        worst_weekday=worst,
    )


def find_patterns(
    entries: Any, locale: str | None = None, client: ChatClient | None = None
) -> Patterns:
    """Recurring emotions, triggers, topics, stress factors and weekday patterns.

    With a `locale`, `text` describes them in words (from the model, or in fixed
    sentences when the model fails). Never raises because of the model.
    """
    patterns = compute_patterns(entries)
    if locale is None:
        return patterns

    locale = normalize_locale(locale)
    if patterns.entry_count < MIN_ENTRIES or not patterns.recurring_emotions:
        patterns.text = i18n_text.text(locale, "patterns_none")
        patterns.source = "fallback"
        return patterns

    try:
        raw = get_client(client).chat_json(
            patterns_messages(describe_patterns(patterns), locale), TEXT_SCHEMA
        )
        patterns.text = RawText.model_validate(raw).text.strip()
        patterns.source = "model"
    except (AIError, ValidationError):
        patterns.text = fallback_text(patterns, locale)
        patterns.source = "fallback"
    return patterns
