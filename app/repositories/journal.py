"""Journal entries, their analysis and tags."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session, selectinload

from app.models import (
    JOURNAL_SEARCH_SQL,
    Emotion,
    JournalEntry,
    JournalEntryEmotion,
    JournalEntryTrigger,
    JournalTag,
)
from app.models.catalog import TRIGGERS, mood_score

from ._common import NotFound, as_uuid
from .emotions import custom_valences, emotions_by_key

EmotionPairs = Iterable[tuple[str, int]]  # (emotion key, intensity 1-5)

_LOAD = (
    selectinload(JournalEntry.emotions),
    selectinload(JournalEntry.triggers),
    selectinload(JournalEntry.tags),
)


def _set_tags(entry: JournalEntry, tag_type: str, values: Iterable[str]) -> None:
    wanted = list(dict.fromkeys(v.strip() for v in values if v.strip()))
    existing = {t.value: t for t in entry.tags if t.tag_type == tag_type}
    keep = [t for t in entry.tags if t.tag_type != tag_type]
    # rows that stay are reused, so nothing is deleted and re-inserted
    keep += [existing.get(v) or JournalTag(tag_type=tag_type, value=v) for v in wanted]
    entry.tags = keep


def create_entry(
    session: Session,
    user_id,
    *,
    body: str,
    locale: str,
    title: str | None = None,
    occurred_at: datetime | None = None,
    emotion_tags: Iterable[str] = (),
    activity_tags: Iterable[str] = (),
) -> JournalEntry:
    entry = JournalEntry(user_id=as_uuid(user_id), body=body, locale=locale, title=title)
    if occurred_at is not None:
        entry.occurred_at = occurred_at
    _set_tags(entry, "emotion", emotion_tags)
    _set_tags(entry, "activity", activity_tags)
    session.add(entry)
    session.flush()
    return entry


def get_entry(session: Session, user_id, entry_id) -> JournalEntry:
    entry = session.scalar(
        sa.select(JournalEntry)
        .options(*_LOAD)
        .where(JournalEntry.id == as_uuid(entry_id), JournalEntry.user_id == as_uuid(user_id))
    )
    if entry is None:
        raise NotFound("journal entry")
    return entry


def _search_filter(session: Session, q: str):
    """Full-text search on Postgres, a plain substring match elsewhere.

    Every word is matched as a prefix, because there is no Bulgarian
    dictionary: "контролно" also finds "контролното".
    """
    words = re.findall(r"\w+", q.lower())
    if not words:
        return sa.false()
    if session.get_bind().dialect.name == "postgresql":
        query = " & ".join(f"{w}:*" for w in words)
        return sa.text(
            f"{JOURNAL_SEARCH_SQL} @@ to_tsquery('simple'::regconfig, :q)"
        ).bindparams(q=query)
    # every word has to appear somewhere in the title or the body. sqlite's
    # lower() only knows ASCII, so the lower and capitalised forms are both tried
    text = sa.func.coalesce(JournalEntry.title, "") + " " + JournalEntry.body
    return sa.and_(
        *(
            sa.or_(*(text.contains(form, autoescape=True) for form in {w, w.capitalize()}))
            for w in words
        )
    )


def list_entries(
    session: Session,
    user_id,
    *,
    q: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    emotion: str | None = None,
    activity: str | None = None,
    cursor=None,
    limit: int = 20,
) -> tuple[list[JournalEntry], str | None]:
    """Newest first. Returns (entries, next_cursor); the cursor is the last entry's id.

    `emotion` matches the analysis (AI or corrected by the user) and the user's
    emotion tags. `start` is included, `end` is not.
    """
    user_id = as_uuid(user_id)
    query = sa.select(JournalEntry).options(*_LOAD).where(JournalEntry.user_id == user_id)

    if q and q.strip():
        query = query.where(_search_filter(session, q.strip()))
    if start is not None:
        query = query.where(JournalEntry.occurred_at >= start)
    if end is not None:
        query = query.where(JournalEntry.occurred_at < end)
    if emotion:
        analysed = (
            sa.select(JournalEntryEmotion.entry_id)
            .join(Emotion, Emotion.id == JournalEntryEmotion.emotion_id)
            .where(Emotion.key == emotion)
        )
        tagged = sa.select(JournalTag.entry_id).where(
            JournalTag.tag_type == "emotion", JournalTag.value == emotion
        )
        query = query.where(sa.or_(JournalEntry.id.in_(analysed), JournalEntry.id.in_(tagged)))
    if activity:
        query = query.where(
            JournalEntry.id.in_(
                sa.select(JournalTag.entry_id).where(
                    JournalTag.tag_type == "activity", JournalTag.value == activity
                )
            )
        )
    if cursor:
        last = session.execute(
            sa.select(JournalEntry.occurred_at, JournalEntry.id).where(
                JournalEntry.id == as_uuid(cursor), JournalEntry.user_id == user_id
            )
        ).first()
        if last is None:
            raise NotFound("cursor")
        query = query.where(
            sa.or_(
                JournalEntry.occurred_at < last.occurred_at,
                sa.and_(JournalEntry.occurred_at == last.occurred_at, JournalEntry.id < last.id),
            )
        )

    query = query.order_by(JournalEntry.occurred_at.desc(), JournalEntry.id.desc())
    rows = list(session.scalars(query.limit(limit + 1)))
    page = rows[:limit]
    next_cursor = str(page[-1].id) if len(rows) > limit and page else None
    return page, next_cursor


def update_entry(
    session: Session,
    user_id,
    entry_id,
    *,
    title: str | None = None,
    clear_title: bool = False,
    body: str | None = None,
    locale: str | None = None,
    occurred_at: datetime | None = None,
    emotion_tags: Iterable[str] | None = None,
    activity_tags: Iterable[str] | None = None,
) -> JournalEntry:
    """Only the given fields change. The analysis is left as it is."""
    entry = get_entry(session, user_id, entry_id)
    if title is not None or clear_title:
        entry.title = None if clear_title else title
    if body is not None:
        entry.body = body
    if locale is not None:
        entry.locale = locale
    if occurred_at is not None:
        entry.occurred_at = occurred_at
    if emotion_tags is not None:
        _set_tags(entry, "emotion", emotion_tags)
    if activity_tags is not None:
        _set_tags(entry, "activity", activity_tags)
    session.flush()
    return entry


def delete_entry(session: Session, user_id, entry_id) -> None:
    session.delete(get_entry(session, user_id, entry_id))
    session.flush()


# ------------------------------------------------------------------ analysis


def _replace_emotions(
    session: Session, entry: JournalEntry, user_id, source: str, emotions: EmotionPairs
) -> dict[str, int]:
    pairs = dict(emotions)
    found = emotions_by_key(session, user_id, pairs)
    entry.emotions = [e for e in entry.emotions if e.source != source]
    session.flush()
    for key, intensity in pairs.items():
        entry.emotions.append(
            JournalEntryEmotion(emotion=found[key], intensity=intensity, source=source)
        )
    return pairs


def _score(session: Session, user_id, pairs: Mapping[str, int]) -> float | None:
    if not pairs:
        return None
    return mood_score(pairs.items(), custom_valences(session, user_id))


def save_analysis(session: Session, user_id, entry_id, analysis: Mapping) -> JournalEntry:
    """Store an analysis object (the AI's shape) on the entry.

    The user's own correction, if any, is kept. Unknown trigger keys are dropped.
    """
    entry = get_entry(session, user_id, entry_id)
    pairs = _replace_emotions(
        session,
        entry,
        user_id,
        "ai",
        [(e["key"], e["intensity"]) for e in analysis.get("emotions", [])],
    )
    triggers = dict.fromkeys(k for k in analysis.get("triggers", []) if k in TRIGGERS)
    entry.triggers = [JournalEntryTrigger(key=key) for key in triggers]

    entry.stress_factors = list(analysis.get("stress_factors", []))
    entry.topics = list(analysis.get("topics", []))
    entry.suggestions = [dict(s) for s in analysis.get("suggestions", [])]
    entry.reflection = analysis.get("reflection")
    entry.crisis = bool(analysis.get("crisis", False))
    entry.ai_status = "ok"
    entry.analyzed_at = datetime.now(UTC)
    # the score follows what is shown: the user's version when there is one
    if not entry.user_emotions:
        entry.mood_score = _score(session, user_id, pairs)
    session.flush()
    return entry


def mark_analysis_failed(session: Session, user_id, entry_id) -> JournalEntry:
    """The model did not answer; the entry stays and can be retried."""
    entry = get_entry(session, user_id, entry_id)
    if entry.ai_status != "ok":
        entry.ai_status = "failed"
    session.flush()
    return entry


def set_user_emotions(
    session: Session, user_id, entry_id, emotions: EmotionPairs
) -> JournalEntry:
    """The user confirms or corrects the emotions. An empty list removes the correction."""
    entry = get_entry(session, user_id, entry_id)
    pairs = _replace_emotions(session, entry, user_id, "user", emotions)
    if not pairs:
        pairs = {e.emotion.key: e.intensity for e in entry.ai_emotions}
    entry.mood_score = _score(session, user_id, pairs)
    session.flush()
    return entry


def clear_analysis(session: Session, user_id, entry_id) -> JournalEntry:
    """Forget the AI part, for example when consent is withdrawn."""
    entry = get_entry(session, user_id, entry_id)
    entry.emotions = [e for e in entry.emotions if e.source != "ai"]
    entry.triggers = []
    entry.stress_factors, entry.topics, entry.suggestions = [], [], []
    entry.reflection = None
    entry.crisis = False
    entry.ai_status = "none"
    entry.analyzed_at = None
    session.flush()
    entry.mood_score = _score(
        session, user_id, {e.emotion.key: e.intensity for e in entry.user_emotions}
    )
    session.flush()
    return entry


# ------------------------------------------------------------------- lookups


def entries_for_emotion(
    session: Session,
    user_id,
    emotion: str,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 50,
) -> list[JournalEntry]:
    """Entries whose shown emotions (user's version, else the AI's) include this one."""
    entries, _ = list_entries(
        session, user_id, emotion=emotion, start=start, end=end, limit=limit * 2
    )
    matching = [e for e in entries if any(x.emotion.key == emotion for x in e.shown_emotions)]
    return matching[:limit]


def previous_entries(
    session: Session, user_id, entry_id, limit: int = 5
) -> list[JournalEntry]:
    """Analysed entries written before this one, newest first."""
    entry = get_entry(session, user_id, entry_id)
    return list(
        session.scalars(
            sa.select(JournalEntry)
            .options(*_LOAD)
            .where(
                JournalEntry.user_id == as_uuid(user_id),
                JournalEntry.id != entry.id,
                JournalEntry.occurred_at < entry.occurred_at,
                JournalEntry.ai_status == "ok",
            )
            .order_by(JournalEntry.occurred_at.desc())
            .limit(limit)
        )
    )


def has_entry_since(session: Session, user_id, since: datetime) -> bool:
    """Did the user write a journal entry at or after `since`?"""
    return (
        session.scalar(
            sa.select(JournalEntry.id)
            .where(JournalEntry.user_id == as_uuid(user_id), JournalEntry.occurred_at >= since)
            .limit(1)
        )
        is not None
    )


def entries_between(
    session: Session, user_id, start: datetime, end: datetime
) -> list[JournalEntry]:
    """Everything in [start, end), oldest first. For summaries and statistics."""
    return list(
        session.scalars(
            sa.select(JournalEntry)
            .options(*_LOAD)
            .where(
                JournalEntry.user_id == as_uuid(user_id),
                JournalEntry.occurred_at >= start,
                JournalEntry.occurred_at < end,
            )
            .order_by(JournalEntry.occurred_at)
        )
    )
