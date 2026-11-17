"""Database rows -> response models. The only place that knows both shapes."""

from __future__ import annotations

from app.extensions import db
from app.models.catalog import mood_score
from app.repositories import emotions as emotions_repo
from app.schemas.common import EmotionScore, Suggestion
from app.schemas.journal import AnalysisOut, JournalListItem, JournalOut
from app.schemas.moods import EmotionOut, MoodOut
from app.models.catalog import SUGGESTION_TYPES, TRIGGERS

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


def _tags(entry, tag_type: str) -> list[str]:
    return [t.value for t in entry.tags if t.tag_type == tag_type]


def analysis_out(entry) -> AnalysisOut | None:
    if entry.ai_status != "ok":
        return None
    user = emotion_scores(entry.user_emotions)
    suggestions = [
        Suggestion(type=s["type"], text=s["text"])
        for s in entry.suggestions or []
        if s.get("type") in SUGGESTION_TYPES and s.get("text")
    ]
    return AnalysisOut(
        emotions=emotion_scores(entry.shown_emotions),
        ai_emotions=emotion_scores(entry.ai_emotions),
        user_emotions=user or None,
        confirmed=bool(user),
        triggers=[t.key for t in entry.triggers if t.key in TRIGGERS],
        stress_factors=list(entry.stress_factors or []),
        topics=list(entry.topics or []),
        mood_score=entry.mood_score if entry.mood_score is not None else 0.0,
        reflection=entry.reflection or "",
        # crisis: no ordinary tips, the UI shows the support card instead
        suggestions=[] if entry.crisis else suggestions,
        crisis=bool(entry.crisis),
        analyzed_at=entry.analyzed_at,
    )


def journal_out(entry) -> JournalOut:
    return JournalOut(
        id=entry.id,
        title=entry.title,
        body=entry.body,
        locale=entry.locale,
        emotion_tags=_tags(entry, "emotion"),
        activity_tags=_tags(entry, "activity"),
        occurred_at=entry.occurred_at,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
        ai_status=entry.ai_status,
        analysis=analysis_out(entry),
    )


def journal_item(entry) -> JournalListItem:
    return JournalListItem(
        id=entry.id,
        title=entry.title,
        excerpt=excerpt(entry.body),
        occurred_at=entry.occurred_at,
        emotion_tags=_tags(entry, "emotion"),
        activity_tags=_tags(entry, "activity"),
        emotions=emotion_scores(entry.shown_emotions),
        mood_score=entry.mood_score,
        ai_status=entry.ai_status,
        crisis=bool(entry.crisis) or check_crisis(entry.body),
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
