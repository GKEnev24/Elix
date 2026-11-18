"""Mood check-ins."""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session, selectinload

from app.models import Emotion, MoodEntry, MoodEntryEmotion

from ._common import NotFound, as_uuid, local, range_bounds
from .emotions import emotions_by_key

EmotionPairs = Iterable[tuple[str, int]]  # (emotion key, intensity 1-5)


def _set_emotions(session: Session, entry: MoodEntry, user_id, emotions: EmotionPairs) -> None:
    pairs = dict(emotions)  # one row per emotion, the last intensity wins
    found = emotions_by_key(session, user_id, pairs)
    entry.emotions.clear()
    session.flush()
    for key, intensity in pairs.items():
        entry.emotions.append(MoodEntryEmotion(emotion=found[key], intensity=intensity))


def create_mood(
    session: Session,
    user_id,
    *,
    mood: int,
    emotions: EmotionPairs = (),
    note: str | None = None,
    occurred_at: datetime | None = None,
) -> MoodEntry:
    entry = MoodEntry(user_id=as_uuid(user_id), mood=mood, note=note)
    if occurred_at is not None:
        entry.occurred_at = occurred_at
    session.add(entry)
    _set_emotions(session, entry, user_id, emotions)
    session.flush()
    return entry


def get_mood(session: Session, user_id, entry_id) -> MoodEntry:
    entry = session.scalar(
        sa.select(MoodEntry)
        .options(selectinload(MoodEntry.emotions))
        .where(MoodEntry.id == as_uuid(entry_id), MoodEntry.user_id == as_uuid(user_id))
    )
    if entry is None:
        raise NotFound("mood entry")
    return entry


def list_moods(
    session: Session,
    user_id,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    emotion: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[MoodEntry]:
    """Newest first. `start` is included, `end` is not."""
    query = (
        sa.select(MoodEntry)
        .options(selectinload(MoodEntry.emotions))
        .where(MoodEntry.user_id == as_uuid(user_id))
    )
    if start is not None:
        query = query.where(MoodEntry.occurred_at >= start)
    if end is not None:
        query = query.where(MoodEntry.occurred_at < end)
    if emotion:
        query = query.where(
            MoodEntry.id.in_(
                sa.select(MoodEntryEmotion.entry_id)
                .join(Emotion, Emotion.id == MoodEntryEmotion.emotion_id)
                .where(Emotion.key == emotion)
            )
        )
    query = query.order_by(MoodEntry.occurred_at.desc(), MoodEntry.id.desc())
    return list(session.scalars(query.limit(limit).offset(offset)))


def update_mood(
    session: Session,
    user_id,
    entry_id,
    *,
    mood: int | None = None,
    emotions: EmotionPairs | None = None,
    note: str | None = None,
    clear_note: bool = False,
    occurred_at: datetime | None = None,
) -> MoodEntry:
    """Only the given fields change."""
    entry = get_mood(session, user_id, entry_id)
    if mood is not None:
        entry.mood = mood
    if note is not None or clear_note:
        entry.note = None if clear_note else note
    if occurred_at is not None:
        entry.occurred_at = occurred_at
    if emotions is not None:
        _set_emotions(session, entry, user_id, emotions)
    session.flush()
    return entry


def delete_mood(session: Session, user_id, entry_id) -> None:
    session.delete(get_mood(session, user_id, entry_id))
    session.flush()


def has_entry_since(session: Session, user_id, since: datetime) -> bool:
    """Did the user check in at or after `since`?"""
    return (
        session.scalar(
            sa.select(MoodEntry.id)
            .where(MoodEntry.user_id == as_uuid(user_id), MoodEntry.occurred_at >= since)
            .limit(1)
        )
        is not None
    )


def calendar_month(
    session: Session, user_id, year: int, month: int, tz: str | None = None
) -> list[dict]:
    """One item per day of the month that has check-ins.

    [{"date": date, "count": 2, "avg_mood": 3.5, "emotions": ["joy", "calm"]}]
    """
    first = date(year, month, 1)
    last = date(year, month, calendar.monthrange(year, month)[1])
    start, end = range_bounds(first, last, tz)
    entries = list_moods(session, user_id, start=start, end=end, limit=10_000)

    days: dict[date, dict] = {}
    for entry in reversed(entries):
        day = local(entry.occurred_at, tz).date()
        item = days.setdefault(day, {"date": day, "count": 0, "total": 0, "emotions": []})
        item["count"] += 1
        item["total"] += entry.mood
        for link in entry.emotions:
            if link.emotion.key not in item["emotions"]:
                item["emotions"].append(link.emotion.key)

    result = []
    for day in sorted(days):
        item = days[day]
        item["avg_mood"] = round(item.pop("total") / item["count"], 2)
        result.append(item)
    return result
