"""The newest entry against the earlier ones. Wording stays at "may suggest"."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from . import i18n_text
from .keys import STRESS_KEYS, normalize_locale
from .ollama import AIError, ChatClient, get_client
from .patterns import TEXT_SCHEMA
from .prompts import compare_messages
from .schemas import Comparison, EntryInput, RawText, to_entries, to_entry

RECENT = 7  # how many earlier entries count as "before"
MOOD_STEP = 0.4  # smaller changes count as "about the same"
STRESS_STEP = 1.0


def _stress(entry: EntryInput) -> float:
    return float(sum(e.intensity for e in entry.emotions if e.key in STRESS_KEYS))


def _numbers(entry: EntryInput, previous: list[EntryInput]) -> Comparison:
    moods = [p.mood_score for p in previous if p.mood_score is not None]
    mood_delta = None
    trend = "unknown"
    if entry.mood_score is not None and moods:
        mood_delta = round(entry.mood_score - sum(moods) / len(moods), 2)
        trend = (
            "improving" if mood_delta >= MOOD_STEP else "worsening" if mood_delta <= -MOOD_STEP else "stable"
        )

    stress_direction = "unknown"
    analysed = [p for p in previous if p.emotions]
    if entry.emotions and analysed:
        delta = _stress(entry) - sum(_stress(p) for p in analysed) / len(analysed)
        stress_direction = "up" if delta >= STRESS_STEP else "down" if delta <= -STRESS_STEP else "same"

    seen_emotions = {e.key for p in previous for e in p.emotions}
    seen_topics = {t.strip().lower() for p in previous for t in p.topics}
    seen_triggers = {t for p in previous for t in p.triggers}

    return Comparison(
        previous_count=len(previous),
        mood_delta=mood_delta,
        trend=trend,
        stress_direction=stress_direction,
        new_emotions=[e.key for e in entry.emotions if e.key not in seen_emotions],
        new_topics=[t for t in entry.topics if t.strip().lower() not in seen_topics],
        repeated_triggers=[t for t in entry.triggers if t in seen_triggers],
        text="",
        source="fallback",
    )


def _facts(entry: EntryInput, previous: list[EntryInput], result: Comparison) -> str:
    mood = {
        "improving": "higher than in the earlier entries",
        "worsening": "lower than in the earlier entries",
        "stable": "about the same as in the earlier entries",
        "unknown": "unknown",
    }[result.trend]
    tension = {
        "up": "stronger than before",
        "down": "lighter than before",
        "same": "about the same as before",
        "unknown": "unknown",
    }[result.stress_direction]
    lines = [
        f"earlier entries compared: {len(previous)}",
        f"mood now: {mood}",
        f"tension (stress, anxiety, fear) now: {tension}",
        "feelings in the newest entry: "
        + (", ".join(f"{e.key} ({e.intensity}/5)" for e in entry.emotions) or "none recorded"),
    ]
    if result.new_emotions:
        lines.append("feelings that did not appear before: " + ", ".join(result.new_emotions))
    if result.new_topics:
        lines.append("new topics: " + ", ".join(result.new_topics))
    if result.repeated_triggers:
        lines.append("areas of life that come up again: " + ", ".join(result.repeated_triggers))
    return "\n".join(lines)


def _fallback_text(result: Comparison, locale: str) -> str:
    parts = [
        i18n_text.text(
            locale,
            {"improving": "compare_better", "worsening": "compare_worse"}.get(
                result.trend, "compare_same"
            ),
        )
    ]
    if result.stress_direction == "up":
        parts.append(i18n_text.text(locale, "compare_stress_up"))
    elif result.stress_direction == "down":
        parts.append(i18n_text.text(locale, "compare_stress_down"))
    if result.new_topics:
        parts.append(
            i18n_text.text(locale, "compare_new_topics", topics=", ".join(result.new_topics[:3]))
        )
    elif result.repeated_triggers:
        parts.append(
            i18n_text.text(
                locale,
                "compare_repeated",
                triggers=i18n_text.join_words(
                    locale, [i18n_text.trigger_name(locale, t) for t in result.repeated_triggers[:2]]
                ),
            )
        )
    return " ".join(parts)


def compare_with_previous(
    entry: Any, previous_entries: Any, locale: str, client: ChatClient | None = None
) -> Comparison:
    """Compare one analysed entry with the entries before it.

    Never raises because of the model: the numbers are always there and the text
    falls back to fixed sentences.
    """
    locale = normalize_locale(locale)
    current = to_entry(entry)
    previous = to_entries(previous_entries)
    # newest last, and only the recent ones matter
    previous.sort(key=lambda p: (p.occurred_at is None, p.occurred_at.timestamp() if p.occurred_at else 0))
    previous = previous[-RECENT:]

    result = _numbers(current, previous)
    if not previous:
        result.text = i18n_text.text(locale, "no_previous")
        return result

    try:
        raw = get_client(client).chat_json(
            compare_messages(_facts(current, previous, result), locale), TEXT_SCHEMA
        )
        result.text = RawText.model_validate(raw).text.strip()
        result.source = "model"
    except (AIError, ValidationError):
        result.text = _fallback_text(result, locale)
    return result
