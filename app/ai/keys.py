"""The fixed key lists the model is allowed to use, taken from the shared catalogue."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from app.models.catalog import (
    DEFAULT_LOCALE,
    EMOTION_KEYS,
    EMOTIONS,
    LOCALES,
    SUGGESTION_TYPES,
    TRIGGERS,
    mood_score,
)

__all__ = [
    "DEFAULT_LOCALE",
    "EMOTIONS",
    "EMOTION_KEYS",
    "LOCALES",
    "STRESS_KEYS",
    "SUGGESTION_TYPES",
    "TRIGGERS",
    "compute_mood_score",
    "normalize_locale",
]

# emotions that count as "stress" when two periods are compared
STRESS_KEYS: frozenset[str] = frozenset({"stress", "anxiety", "fear"})


def normalize_locale(locale: str | None) -> str:
    value = (locale or "").strip().lower()[:2]
    return value if value in LOCALES else DEFAULT_LOCALE


def compute_mood_score(
    emotions: Iterable[tuple[str, int]],
    custom_valences: Mapping[str, float] | None = None,
) -> float:
    """Intensity-weighted mean valence of (key, intensity) pairs, kept inside -2..2."""
    return max(-2.0, min(2.0, mood_score(emotions, custom_valences)))
