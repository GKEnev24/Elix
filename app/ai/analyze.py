"""Entry analysis: emotions, triggers, stress factors, topics, reflection, suggestions."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from pydantic import ValidationError

from . import i18n_text
from .crisis import check_crisis, has_safe_phrase, strip_safe
from .keys import (
    EMOTION_KEYS,
    SUGGESTION_TYPES,
    TRIGGERS,
    compute_mood_score,
    normalize_locale,
)
from .ollama import AIError, ChatClient, ModelBadOutput, ModelUnavailable, get_client
from .prompts import analysis_messages, crisis_check_messages
from .schemas import (
    Analysis,
    CustomEmotion,
    EmotionScore,
    RawAnalysis,
    RawCrisisCheck,
    Suggestion,
)

MAX_PHRASE_LENGTH = 60

# The analysis prompt with its examples is about 2800 tokens and the model context
# is 4096 with up to 900 for the answer, so the entry gets roughly 400 tokens.
# Measured: a 1500-character Bulgarian entry made a 3214-token prompt, too much;
# 1200 characters fit. Longer entries keep their start and their end.
MAX_ENTRY_CHARS = 1000  # lowered from 1200 to make room for the school glossary and hints


def shorten_for_model(text: str, limit: int) -> str:
    """Keep the text under `limit` characters: the first two thirds and the last third."""
    text = text.strip()
    if len(text) <= limit:
        return text
    head = (limit * 2) // 3
    tail = limit - head - 3
    return f"{text[:head].rstrip()} … {text[-tail:].lstrip()}"

CRISIS_CHECK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "category": {
            "type": "string",
            "enum": ["none", "death_wish", "suicide", "self_harm", "abuse_or_danger"],
        },
        "evidence": {"type": "string"},
    },
    "required": ["category", "evidence"],
}


def analysis_schema(emotion_keys: Sequence[str]) -> dict[str, Any]:
    """What the model is asked to produce (it does not compute the mood score)."""
    return {
        "type": "object",
        "properties": {
            "emotions": {
                "type": "array",
                "minItems": 1,
                "maxItems": 4,
                "items": {
                    "type": "object",
                    "properties": {
                        "key": {"type": "string", "enum": list(emotion_keys)},
                        "intensity": {"type": "integer", "minimum": 1, "maximum": 5},
                    },
                    "required": ["key", "intensity"],
                },
            },
            "triggers": {
                "type": "array",
                "minItems": 1,
                "maxItems": 3,
                "items": {"type": "string", "enum": list(TRIGGERS)},
            },
            "stress_factors": {"type": "array", "maxItems": 3, "items": {"type": "string"}},
            "topics": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"type": "string"}},
            "reflection": {"type": "string"},
            "suggestions": {
                "type": "array",
                "minItems": 2,
                "maxItems": 3,
                "items": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "enum": list(SUGGESTION_TYPES)},
                        "text": {"type": "string"},
                    },
                    "required": ["type", "text"],
                },
            },
            "crisis": {"type": "boolean"},
        },
        "required": [
            "emotions",
            "triggers",
            "stress_factors",
            "topics",
            "reflection",
            "suggestions",
            "crisis",
        ],
    }


# some models leak a bit of JSON punctuation into the end of a string, like `.”}],"`
_JSON_TAIL = re.compile(r'["“”]?\s*[}\]][}\]{\[,"“”\s]*$')


_HTML_TAG = re.compile(r"</?[a-zA-Z][^<>]{0,40}>")


def clean_text(value: str) -> str:
    """Remove stray HTML tags and JSON punctuation the model sometimes leaves at the end."""
    value = _HTML_TAG.sub("", value).strip()
    previous = None
    while previous != value:
        previous = value
        value = _JSON_TAIL.sub("", value).strip()
        value = re.sub(r'\s*["“”]$', "", value) if value.count("“") < value.count("”") else value
    return value


def _clean_phrases(values: Sequence[str], limit: int) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        phrase = clean_text(value).strip(" .,;:")
        if not phrase or len(phrase) > MAX_PHRASE_LENGTH or phrase.lower() in seen:
            continue
        seen.add(phrase.lower())
        result.append(phrase)
    return result[:limit]


def clean_suggestions(raw: Sequence[Any], limit: int) -> list[Suggestion]:
    """Keep suggestions with a known type and some text; drop the rest."""
    result: list[Suggestion] = []
    for item in raw:
        kind = item.type.strip().lower()
        text = clean_text(item.text)
        if kind in SUGGESTION_TYPES and text:
            result.append(Suggestion(type=kind, text=text))
    return result[:limit]


def _to_analysis(
    raw: Any, keyword_crisis: bool, custom_valences: dict[str, float]
) -> Analysis:
    try:
        parsed = RawAnalysis.model_validate(raw)
    except ValidationError as exc:
        # only the shape of the problem, never the content
        raise ModelBadOutput(f"analysis has the wrong shape ({exc.error_count()} errors)") from None

    allowed = set(EMOTION_KEYS) | set(custom_valences)
    emotions: list[EmotionScore] = []
    for item in parsed.emotions:
        key = item.key.strip()
        if key not in allowed:
            key = key.lower()
        if key not in allowed or any(e.key == key for e in emotions):
            continue
        intensity = min(5, max(1, round(item.intensity)))
        emotions.append(EmotionScore(key=key, intensity=intensity))
    if not emotions:
        raise ModelBadOutput("no valid emotion in the analysis")
    emotions = emotions[:4]

    triggers: list[str] = []
    for value in parsed.triggers:
        key = value.strip().lower()
        if key in TRIGGERS and key not in triggers:
            triggers.append(key)
    if not triggers:
        triggers.append("other")

    reflection = clean_text(parsed.reflection) or parsed.reflection.strip()
    if not reflection:
        raise ModelBadOutput("empty reflection in the analysis")

    suggestions = clean_suggestions(parsed.suggestions, 3)
    if len(suggestions) < 2:
        raise ModelBadOutput("not enough valid suggestions in the analysis")

    return Analysis(
        emotions=emotions,
        triggers=triggers[:3],
        stress_factors=_clean_phrases(parsed.stress_factors, 3),
        topics=_clean_phrases(parsed.topics, 3),
        mood_score=compute_mood_score(
            ((e.key, e.intensity) for e in emotions), custom_valences
        ),
        reflection=reflection,
        suggestions=suggestions,
        crisis=keyword_crisis or parsed.crisis,
    )


def confirm_crisis(text: str, client: ChatClient | None = None) -> bool:
    """One focused question, asked when the model flagged a crisis the keywords did not.

    The model sometimes marks plain heartbreak as a crisis. If this check itself
    fails, the flag stays on. The user's safe phrases are cut out first, so the
    question is about the rest of the text; if nothing is left, it is not a crisis.
    """
    if has_safe_phrase(text):
        text = strip_safe(text)
        if sum(ch.isalpha() for ch in text) < 3:
            return False
    try:
        raw = get_client(client).chat_json(crisis_check_messages(text), CRISIS_CHECK_SCHEMA)
        return RawCrisisCheck.model_validate(raw).category.strip().lower() != "none"
    except (AIError, ValidationError):
        return True


def _crisis_fallback(locale: str) -> Analysis:
    """Used when the keyword check fired and the model gave nothing usable,
    so the support card is still shown."""
    emotions = [EmotionScore(key="sadness", intensity=5)]
    return Analysis(
        emotions=emotions,
        triggers=["other"],
        mood_score=compute_mood_score((e.key, e.intensity) for e in emotions),
        reflection=i18n_text.text(locale, "crisis_reflection"),
        suggestions=[
            Suggestion(type="goal", text=i18n_text.text(locale, "crisis_step_talk")),
            Suggestion(type="goal", text=i18n_text.text(locale, "crisis_step_call")),
        ],
        crisis=True,
    )


def analyze_entry(
    text: str,
    locale: str,
    custom_emotions: Sequence[Any] | None = None,
    client: ChatClient | None = None,
    corrections: Sequence[Any] | None = None,
    exam_period: bool = False,
) -> Analysis:
    """Analyse one entry.

    `corrections` are this student's own top corrections (from
    `top_corrections(user_id)`), each {ai_key, user_key, count, word?}; at most
    five are used. `exam_period` marks study pressure as an exam-period stress
    factor.

    Raises `ModelUnavailable` or `ModelBadOutput` when no usable analysis could be
    produced after one retry, so the caller can save the entry as failed.
    """
    locale = normalize_locale(locale)
    text = (text or "").strip()
    if not text:
        raise ValueError("text is empty")

    custom = [
        c if isinstance(c, CustomEmotion) else CustomEmotion.model_validate(c)
        for c in custom_emotions or []
    ]
    custom_valences = {c.key: c.valence for c in custom}
    schema = analysis_schema([*EMOTION_KEYS, *custom_valences])

    # the keyword check sees the whole text; the model only a shortened copy
    keyword_crisis = check_crisis(text, locale)
    model_text = shorten_for_model(text, MAX_ENTRY_CHARS)
    hints = [dict(c) if not isinstance(c, dict) else c for c in corrections or []]
    messages = analysis_messages(model_text, locale, custom, hints, exam_period)
    chat = get_client(client)

    last_error: AIError | None = None
    for _ in range(2):
        try:
            analysis = _to_analysis(chat.chat_json(messages, schema), keyword_crisis, custom_valences)
        except ModelBadOutput as exc:
            last_error = exc  # a second try often gives valid output
            continue
        except ModelUnavailable as exc:
            last_error = exc  # down or busy: retrying now would only wait longer
            break
        if analysis.crisis and not keyword_crisis:
            analysis.crisis = confirm_crisis(model_text, chat)
        return analysis

    if keyword_crisis:
        return _crisis_fallback(locale)
    assert last_error is not None
    raise last_error
