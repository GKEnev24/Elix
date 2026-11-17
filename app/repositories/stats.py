"""Statistics over a user's mood check-ins and journal entries.

Mood is always on the -2..2 scale here: a journal entry contributes its
mood_score, a check-in contributes (mood - 3). Periods are UTC datetimes,
`start` included and `end` not; days and weekdays are counted in the user's
time zone. The numbers describe what was recorded, they do not explain it.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from math import sqrt

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import FACTOR_COLUMNS, JournalEntry, MoodEntry

from ._common import as_uuid, local, range_bounds, today, week_start
from .factors import factors_range
from .journal import entries_between
from .moods import list_moods


def _avg(values: list[float]) -> float:
    return round(sum(values) / len(values), 2) if values else 0.0


def mood_points(
    session: Session, user_id, start: datetime, end: datetime
) -> list[tuple[datetime, float]]:
    """(when, mood -2..2) for every check-in and analysed journal entry, oldest first."""
    user_id = as_uuid(user_id)
    points = [
        (when, float(mood - 3))
        for when, mood in session.execute(
            sa.select(MoodEntry.occurred_at, MoodEntry.mood).where(
                MoodEntry.user_id == user_id,
                MoodEntry.occurred_at >= start,
                MoodEntry.occurred_at < end,
            )
        )
    ]
    points += [
        (when, float(score))
        for when, score in session.execute(
            sa.select(JournalEntry.occurred_at, JournalEntry.mood_score).where(
                JournalEntry.user_id == user_id,
                JournalEntry.occurred_at >= start,
                JournalEntry.occurred_at < end,
                JournalEntry.mood_score.is_not(None),
            )
        )
    ]
    points.sort(key=lambda p: p[0])
    return points


def total_entries(session: Session, user_id, start: datetime, end: datetime) -> dict:
    user_id = as_uuid(user_id)

    def count(model):
        return session.scalar(
            sa.select(sa.func.count())
            .select_from(model)
            .where(model.user_id == user_id, model.occurred_at >= start, model.occurred_at < end)
        )

    return {"moods": count(MoodEntry), "journal": count(JournalEntry)}


def emotion_frequency(session: Session, user_id, start: datetime, end: datetime) -> list[dict]:
    """[{"key", "count", "avg_intensity"}], most frequent first.

    Counts check-in emotions and, for journal entries, the shown emotions
    (the user's correction when there is one, otherwise the AI's).
    """
    intensities: dict[str, list[int]] = defaultdict(list)
    for entry in list_moods(session, user_id, start=start, end=end, limit=100_000):
        for link in entry.emotions:
            intensities[link.emotion.key].append(link.intensity)
    for entry in entries_between(session, user_id, start, end):
        for link in entry.shown_emotions:
            intensities[link.emotion.key].append(link.intensity)

    rows = [
        {"key": key, "count": len(values), "avg_intensity": _avg(values)}
        for key, values in intensities.items()
    ]
    rows.sort(key=lambda r: (-r["count"], -r["avg_intensity"], r["key"]))
    return rows


def daily_mood(
    session: Session, user_id, start: datetime, end: datetime, tz: str | None = None
) -> list[dict]:
    """[{"date", "avg_mood", "count"}] for the days that have data, oldest first."""
    days: dict[date, list[float]] = defaultdict(list)
    for when, mood in mood_points(session, user_id, start, end):
        days[local(when, tz).date()].append(mood)
    return [
        {"date": day, "avg_mood": _avg(values), "count": len(values)}
        for day, values in sorted(days.items())
    ]


def weekday_averages(
    session: Session, user_id, start: datetime, end: datetime, tz: str | None = None
) -> list[dict]:
    """Always 7 items, 0 = Monday: [{"weekday", "avg_mood", "count"}]."""
    weekdays: dict[int, list[float]] = defaultdict(list)
    for when, mood in mood_points(session, user_id, start, end):
        weekdays[local(when, tz).weekday()].append(mood)
    return [
        {"weekday": d, "avg_mood": _avg(weekdays[d]), "count": len(weekdays[d])}
        for d in range(7)
    ]


def weekly_trend(
    session: Session, user_id, start: datetime, end: datetime, tz: str | None = None
) -> list[dict]:
    """[{"week_start" (a Monday), "avg_mood", "count"}], oldest first."""
    weeks: dict[date, list[float]] = defaultdict(list)
    for when, mood in mood_points(session, user_id, start, end):
        weeks[week_start(local(when, tz).date())].append(mood)
    return [
        {"week_start": week, "avg_mood": _avg(values), "count": len(values)}
        for week, values in sorted(weeks.items())
    ]


def trigger_mood(session: Session, user_id, start: datetime, end: datetime) -> list[dict]:
    """[{"key", "count", "avg_mood"}] from analysed journal entries, most frequent first."""
    moods: dict[str, list[float]] = defaultdict(list)
    for entry in entries_between(session, user_id, start, end):
        if entry.mood_score is None:
            continue
        for trigger in entry.triggers:
            moods[trigger.key].append(entry.mood_score)
    rows = [
        {"key": key, "count": len(values), "avg_mood": _avg(values)}
        for key, values in moods.items()
    ]
    rows.sort(key=lambda r: (-r["count"], r["key"]))
    return rows


def distribution(session: Session, user_id, start: datetime, end: datetime) -> dict[int, int]:
    """How many records fall on each mood level, 1 (lowest) to 5 (highest)."""
    levels = dict.fromkeys(range(1, 6), 0)
    for _, mood in mood_points(session, user_id, start, end):
        level = int(mood + 3 + 0.5)  # round half up, -2..2 -> 1..5
        levels[min(5, max(1, level))] += 1
    return levels


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 3:
        return None
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    dx = [x - mean_x for x in xs]
    dy = [y - mean_y for y in ys]
    spread = sqrt(sum(d * d for d in dx) * sum(d * d for d in dy))
    if spread == 0:
        return None
    return round(sum(a * b for a, b in zip(dx, dy, strict=True)) / spread, 2)


def factor_mood_correlation(
    session: Session, user_id, start: date, end: date, tz: str | None = None
) -> list[dict]:
    """How each numeric daily factor moves together with that day's average mood.

    [{"factor", "r", "days"}]: r is Pearson's coefficient, None when there are
    fewer than 3 days with both values or no variation. An association only.
    """
    utc_start, utc_end = range_bounds(start, end, tz)
    mood_by_day = {
        d["date"]: d["avg_mood"] for d in daily_mood(session, user_id, utc_start, utc_end, tz)
    }
    rows = factors_range(session, user_id, start, end)

    result = []
    for factor, column in FACTOR_COLUMNS.items():
        xs, ys = [], []
        for row in rows:
            value = getattr(row, column)
            if value is not None and row.date in mood_by_day:
                xs.append(float(value))
                ys.append(mood_by_day[row.date])
        result.append({"factor": factor, "r": _pearson(xs, ys), "days": len(xs)})
    return result


def period_summary(
    session: Session, user_id, start: datetime, end: datetime, top: int = 3
) -> dict:
    points = mood_points(session, user_id, start, end)
    return {
        "avg_mood": _avg([mood for _, mood in points]) if points else None,
        "count": len(points),
        "top_emotions": emotion_frequency(session, user_id, start, end)[:top],
    }


def compare_weeks(
    session: Session, user_id, tz: str | None = None, day: date | None = None
) -> dict:
    """This week (Monday to Sunday, containing `day`, default today) against the one before.

    {"this_week": {...}, "last_week": {...}, "mood_change": float | None}
    """
    monday = week_start(day or today(tz))
    this_start, this_end = range_bounds(monday, monday + timedelta(days=6), tz)
    last_start, _ = range_bounds(monday - timedelta(days=7), monday - timedelta(days=1), tz)

    this_week = period_summary(session, user_id, this_start, this_end)
    last_week = period_summary(session, user_id, last_start, this_start)
    this_week["week_start"] = monday
    last_week["week_start"] = monday - timedelta(days=7)

    change = None
    if this_week["avg_mood"] is not None and last_week["avg_mood"] is not None:
        change = round(this_week["avg_mood"] - last_week["avg_mood"], 2)
    return {"this_week": this_week, "last_week": last_week, "mood_change": change}
