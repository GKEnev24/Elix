"""Database rows -> response models. The only place that knows both shapes."""

from __future__ import annotations

from app.extensions import db
from app.models.catalog import mood_score
from app.repositories import emotions as emotions_repo
from app.schemas.common import EmotionScore
from app.schemas.moods import EmotionOut, MoodOut

EXCERPT_LENGTH = 180


def check_crisis(text: str | None, locale: str | None = None) -> bool:
    if not text:
        return False
    try:
        from app.ai import check_crisis as ai_check
    except ImportError:
        return False
    return ai_check(text, locale)


def excerpt(text: str, length: int = EXCERPT_LENGTH) -> str:
    text = " ".join(text.split())
    return text if len(text) <= length else text[: length - 1].rstrip() + "…"


def emotion_scores(links) -> list[EmotionScore]:
    scores = [EmotionScore(key=link.emotion.key, intensity=link.intensity) for link in links]
    scores.sort(key=lambda s: -s.intensity)
    return scores


def mood_out(entry, custom_valences: dict[str, int] | None = None) -> MoodOut:
    pairs = [(link.emotion.key, link.intensity) for link in entry.emotions]
    if custom_valences is None:
        custom_valences = emotions_repo.custom_valences(db.session, entry.user_id)
    return MoodOut(
        id=entry.id,
        mood=entry.mood,
        emotions=emotion_scores(entry.emotions),
        note=entry.note,
        occurred_at=entry.occurred_at,
        mood_score=mood_score(pairs, custom_valences),
        crisis=check_crisis(entry.note),
    )


def emotion_out(emotion) -> EmotionOut:
    return EmotionOut(
        key=emotion.key,
        id=None if emotion.is_builtin else emotion.id,
        name=emotion.label,
        valence=emotion.valence,
        color=emotion.color,
        is_builtin=emotion.is_builtin,
    )
