"""Shared constants: emotions, triggers, daily factors, suggestion types.

Everything is stored and exchanged as these English keys and translated only
in the UI. This module has no imports from the rest of the app, so it is safe
to import from anywhere.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

LOCALES = ("bg", "en")
DEFAULT_LOCALE = "bg"

# ---------------------------------------------------------------- emotions

VALENCE_MIN, VALENCE_MAX = -2, 2
INTENSITY_MIN, INTENSITY_MAX = 1, 5
MOOD_MIN, MOOD_MAX = 1, 5

# key -> valence, from -2 (very unpleasant) to 2 (very pleasant)
EMOTIONS: dict[str, int] = {
    "joy": 2,
    "gratitude": 2,
    "pride": 2,
    "excitement": 2,
    "calm": 1,
    "confusion": -1,
    "tiredness": -1,
    "disappointment": -1,
    "sadness": -2,
    "anxiety": -2,
    "stress": -2,
    "anger": -2,
    "loneliness": -2,
    "fear": -2,
}
EMOTION_KEYS = tuple(EMOTIONS)

# one fixed colour per emotion, used by chips and every chart
EMOTION_COLORS: dict[str, str] = {
    "joy": "#f6c445",
    "gratitude": "#f29e6d",
    "pride": "#e58fb1",
    "excitement": "#f2775c",
    "calm": "#7cc6a4",
    "confusion": "#b9a7d6",
    "tiredness": "#a9b4c2",
    "disappointment": "#8fa3c8",
    "sadness": "#6c8fd6",
    "anxiety": "#9b7fd1",
    "stress": "#d9745f",
    "anger": "#c9504a",
    "loneliness": "#6f7fa8",
    "fear": "#58608f",
}
DEFAULT_CUSTOM_COLOR = "#8a94a6"

# a user's own emotion has the key "custom:<emotion id>"
CUSTOM_PREFIX = "custom:"


def is_builtin_emotion(key: str) -> bool:
    return key in EMOTIONS


def is_custom_emotion(key: str) -> bool:
    return key.startswith(CUSTOM_PREFIX) and len(key) > len(CUSTOM_PREFIX)


def custom_emotion_key(emotion_id: object) -> str:
    return f"{CUSTOM_PREFIX}{emotion_id}"


def mood_score(
    emotions: Iterable[tuple[str, int]],
    custom_valences: Mapping[str, int] | None = None,
) -> float:
    """Intensity-weighted mean valence, -2..2, rounded to 2 decimals.

    `emotions` is (key, intensity) pairs. Valences of custom emotions are
    passed in `custom_valences`; keys with no known valence are ignored.
    """
    total = 0
    weighted = 0
    for key, intensity in emotions:
        valence = EMOTIONS.get(key)
        if valence is None and custom_valences is not None:
            valence = custom_valences.get(key)
        if valence is None:
            continue
        total += intensity
        weighted += valence * intensity
    if total == 0:
        return 0.0
    return round(weighted / total, 2)


# ---------------------------------------------------------------- triggers

TRIGGERS = (
    "school",
    "family",
    "friends",
    "relationships",
    "health",
    "sleep",
    "self",
    "future",
    "work",
    "other",
)


def is_trigger(key: str) -> bool:
    return key in TRIGGERS


# ----------------------------------------------------------- daily factors

# key -> (kind, min, max). kind: "scale" 1-5, "hours", "minutes", "list" (free text items)
FACTORS: dict[str, tuple[str, float | None, float | None]] = {
    "sleep_quality": ("scale", 1, 5),
    "sleep_hours": ("hours", 0, 24),
    "school_work": ("scale", 1, 5),
    "physical_activity": ("minutes", 0, 1440),
    "social": ("scale", 1, 5),
    "free_time": ("minutes", 0, 1440),
    "stress_level": ("scale", 1, 5),
    "events": ("list", None, None),
    "achievements": ("list", None, None),
}
FACTOR_KEYS = tuple(FACTORS)
# the factors that are numbers, so they can be compared with mood
NUMERIC_FACTORS = tuple(k for k, (kind, _, _) in FACTORS.items() if kind != "list")

# ------------------------------------------------------------- suggestions

SUGGESTION_TYPES = (
    "breathing",
    "mindfulness",
    "relaxation",
    "journaling_prompt",
    "habit",
    "time_management",
    "study_break",
    "goal",
)

# ------------------------------------------------- small enums used in tables

AI_STATUSES = ("none", "ok", "failed")
EMOTION_SOURCES = ("ai", "user")
TAG_TYPES = ("emotion", "activity")
CHAT_ROLES = ("user", "assistant")
GOAL_STATUSES = ("active", "done", "dropped")
PROFILE_VISIBILITIES = ("private", "public")
AI_CACHE_KINDS = ("summary_week", "summary_month", "recommendations", "insights")
AI_CACHE_SOURCES = ("model", "fallback")

# ------------------------------------------------- experiments and school life

EXPERIMENT_STATUSES = ("draft", "active", "done", "cancelled")
# what an experiment watches: the mood score or one of the numeric daily factors
EXPERIMENT_TARGETS = ("mood_score",) + NUMERIC_FACTORS
CHECKIN_SOURCES = ("quick", "full")
QUICK_CHECKIN_MAX_EMOTIONS = 3
EXAM_PERIODS = ("none", "test", "exam", "matura")
SCHOOL_EVENT_KINDS = ("test", "exam", "matura", "deadline", "other")

# fewest days per group before a comparison is shown as more than "not enough data yet"
MIN_SAMPLE_DAYS = 4
