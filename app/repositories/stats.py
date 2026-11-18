"""Statistics over a user's mood check-ins and journal entries.

Mood is always on the -2..2 scale here: a journal entry contributes its
mood_score, a check-in contributes (mood - 3). Periods are UTC datetimes,
`start` included and `end` not; days and weekdays are counted in the user's
time zone. The numbers describe what was recorded, they do not explain it.

Every function loads the period once with three small queries (_Snapshot)
and computes in memory. A page that needs several numbers for the same
period should call period_bundle() or dashboard_bundle(), which load once
and compute everything.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from math import sqrt

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import (
    FACTOR_COLUMNS,
    Emotion,
    JournalEntry,
    JournalEntryEmotion,
    JournalEntryTrigger,
    MoodEntry,
    MoodEntryEmotion,
)

from ._common import as_utc, as_uuid, local, range_bounds, today, week_start
from .factors import factors_range


def _avg(values: list[float]) -> float:
    return round(sum(values) / len(values), 2) if values else 0.0


# --------------------------------------------------------------- loading


@dataclass
class _Snapshot:
    """Everything the statistics need for one period, oldest first."""

    points: list[tuple[datetime, float]] = field(default_factory=list)  # (when, mood -2..2)
    emotions: list[tuple[datetime, str, int]] = field(default_factory=list)  # (when, key, intensity)
    triggers: list[tuple[datetime, str, float]] = field(default_factory=list)  # (when, key, mood)
    checkins: list[datetime] = field(default_factory=list)
    journal: list[datetime] = field(default_factory=list)

    def slice(self, start: datetime, end: datetime) -> _Snapshot:
        start, end = as_utc(start), as_utc(end)

        def keep(rows):
            return [r for r in rows if start <= as_utc(r[0] if isinstance(r, tuple) else r) < end]

        return _Snapshot(
            keep(self.points), keep(self.emotions), keep(self.triggers),
            keep(self.checkins), keep(self.journal),
        )


def _load(
    session: Session, user_id, start: datetime, end: datetime,
    emotions: bool = True, triggers: bool = True,
) -> _Snapshot:
    """Check-ins and journal entries (with their emotions), and triggers.

    Without emotions only the two lean mood queries run; without triggers
    the trigger query is skipped.
    """
    uid = as_uuid(user_id)
    snap = _Snapshot()
    if not emotions:
        for when, mood in session.execute(
            sa.select(MoodEntry.occurred_at, MoodEntry.mood).where(
                MoodEntry.user_id == uid, MoodEntry.occurred_at >= start,
                MoodEntry.occurred_at < end)
        ):
            snap.checkins.append(when)
            snap.points.append((when, float(mood - 3)))
        for when, score in session.execute(
            sa.select(JournalEntry.occurred_at, JournalEntry.mood_score).where(
                JournalEntry.user_id == uid, JournalEntry.occurred_at >= start,
                JournalEntry.occurred_at < end)
        ):
            snap.journal.append(when)
            if score is not None:
                snap.points.append((when, float(score)))
        if triggers:
            _load_triggers(session, uid, start, end, snap)
        snap.points.sort(key=lambda r: as_utc(r[0]))
        return snap

    seen: set = set()
    for entry_id, when, mood, key, intensity in session.execute(
        sa.select(MoodEntry.id, MoodEntry.occurred_at, MoodEntry.mood, Emotion.key,
                  MoodEntryEmotion.intensity)
        .select_from(MoodEntry)
        .outerjoin(MoodEntryEmotion, MoodEntryEmotion.entry_id == MoodEntry.id)
        .outerjoin(Emotion, Emotion.id == MoodEntryEmotion.emotion_id)
        .where(MoodEntry.user_id == uid, MoodEntry.occurred_at >= start,
               MoodEntry.occurred_at < end)
    ):
        if entry_id not in seen:
            seen.add(entry_id)
            snap.checkins.append(when)
            snap.points.append((when, float(mood - 3)))
        if key is not None:
            snap.emotions.append((when, key, intensity))

    # the user's corrected emotions replace the AI's for the same entry
    entries: dict = {}
    for entry_id, when, score, key, intensity, source in session.execute(
        sa.select(JournalEntry.id, JournalEntry.occurred_at, JournalEntry.mood_score, Emotion.key,
                  JournalEntryEmotion.intensity, JournalEntryEmotion.source)
        .select_from(JournalEntry)
        .outerjoin(JournalEntryEmotion, JournalEntryEmotion.entry_id == JournalEntry.id)
        .outerjoin(Emotion, Emotion.id == JournalEntryEmotion.emotion_id)
        .where(JournalEntry.user_id == uid, JournalEntry.occurred_at >= start,
               JournalEntry.occurred_at < end)
    ):
        item = entries.setdefault(entry_id, {"when": when, "score": score, "ai": [], "user": []})
        if key is not None:
            item[source].append((key, intensity))
    for item in entries.values():
        snap.journal.append(item["when"])
        if item["score"] is not None:
            snap.points.append((item["when"], float(item["score"])))
        for key, intensity in item["user"] or item["ai"]:
            snap.emotions.append((item["when"], key, intensity))

    if triggers:
        _load_triggers(session, uid, start, end, snap)
    for rows in (snap.points, snap.emotions):
        rows.sort(key=lambda r: as_utc(r[0]))
    return snap


def _load_triggers(session, uid, start, end, snap: _Snapshot) -> None:
    for when, key, score in session.execute(
        sa.select(JournalEntry.occurred_at, JournalEntryTrigger.key, JournalEntry.mood_score)
        .join(JournalEntryTrigger, JournalEntryTrigger.entry_id == JournalEntry.id)
        .where(JournalEntry.user_id == uid, JournalEntry.occurred_at >= start,
               JournalEntry.occurred_at < end, JournalEntry.mood_score.is_not(None))
    ):
        snap.triggers.append((when, key, float(score)))
    snap.triggers.sort(key=lambda r: as_utc(r[0]))


def _points(session, user_id, start, end) -> _Snapshot:
    return _load(session, user_id, start, end, emotions=False, triggers=False)


# ------------------------------------------------------- computing (no I/O)


def _counts(snap: _Snapshot) -> dict:
    return {"moods": len(snap.checkins), "journal": len(snap.journal)}


def _emotion_frequency(snap: _Snapshot) -> list[dict]:
    intensities: dict[str, list[int]] = defaultdict(list)
    for _, key, intensity in snap.emotions:
        intensities[key].append(intensity)
    rows = [
        {"key": key, "count": len(values), "avg_intensity": _avg(values)}
        for key, values in intensities.items()
    ]
    rows.sort(key=lambda r: (-r["count"], -r["avg_intensity"], r["key"]))
    return rows


def _daily(snap: _Snapshot, tz: str | None) -> list[dict]:
    days: dict[date, list[float]] = defaultdict(list)
    for when, mood in snap.points:
        days[local(when, tz).date()].append(mood)
    return [
        {"date": day, "avg_mood": _avg(values), "count": len(values)}
        for day, values in sorted(days.items())
    ]


def _weekdays(snap: _Snapshot, tz: str | None) -> list[dict]:
    weekdays: dict[int, list[float]] = defaultdict(list)
    for when, mood in snap.points:
        weekdays[local(when, tz).weekday()].append(mood)
    return [
        {"weekday": d, "avg_mood": _avg(weekdays[d]), "count": len(weekdays[d])}
        for d in range(7)
    ]


def _weekly(snap: _Snapshot, tz: str | None) -> list[dict]:
    weeks: dict[date, list[float]] = defaultdict(list)
    for when, mood in snap.points:
        weeks[week_start(local(when, tz).date())].append(mood)
    return [
        {"week_start": week, "avg_mood": _avg(values), "count": len(values)}
        for week, values in sorted(weeks.items())
    ]


def _triggers(snap: _Snapshot) -> list[dict]:
    moods: dict[str, list[float]] = defaultdict(list)
    for _, key, mood in snap.triggers:
        moods[key].append(mood)
    rows = [
        {"key": key, "count": len(values), "avg_mood": _avg(values)}
        for key, values in moods.items()
    ]
    rows.sort(key=lambda r: (-r["count"], r["key"]))
    return rows


def _distribution(snap: _Snapshot) -> dict[int, int]:
    levels = dict.fromkeys(range(1, 6), 0)
    for _, mood in snap.points:
        level = int(mood + 3 + 0.5)  # round half up, -2..2 -> 1..5
        levels[min(5, max(1, level))] += 1
    return levels


def _summary(snap: _Snapshot, top: int = 3) -> dict:
    moods = [mood for _, mood in snap.points]
    return {
        "avg_mood": _avg(moods) if moods else None,
        "count": len(moods),
        "top_emotions": _emotion_frequency(snap)[:top],
    }


# ------------------------------------------------------------ public API


def mood_points(
    session: Session, user_id, start: datetime, end: datetime
) -> list[tuple[datetime, float]]:
    """(when, mood -2..2) for every check-in and analysed journal entry, oldest first."""
    return _points(session, user_id, start, end).points


def total_entries(session: Session, user_id, start: datetime, end: datetime) -> dict:
    """{"moods": check-ins, "journal": journal entries} in the period."""
    uid = as_uuid(user_id)

    def count(model):
        return session.scalar(
            sa.select(sa.func.count())
            .select_from(model)
            .where(model.user_id == uid, model.occurred_at >= start, model.occurred_at < end)
        )

    return {"moods": count(MoodEntry), "journal": count(JournalEntry)}


def emotion_frequency(session: Session, user_id, start: datetime, end: datetime) -> list[dict]:
    """[{"key", "count", "avg_intensity"}], most frequent first.

    Counts check-in emotions and, for journal entries, the shown emotions
    (the user's correction when there is one, otherwise the AI's).
    """
    return _emotion_frequency(_load(session, user_id, start, end, triggers=False))


def daily_mood(
    session: Session, user_id, start: datetime, end: datetime, tz: str | None = None
) -> list[dict]:
    """[{"date", "avg_mood", "count"}] for the days that have data, oldest first."""
    return _daily(_points(session, user_id, start, end), tz)


def weekday_averages(
    session: Session, user_id, start: datetime, end: datetime, tz: str | None = None
) -> list[dict]:
    """Always 7 items, 0 = Monday: [{"weekday", "avg_mood", "count"}]."""
    return _weekdays(_points(session, user_id, start, end), tz)


def weekly_trend(
    session: Session, user_id, start: datetime, end: datetime, tz: str | None = None
) -> list[dict]:
    """[{"week_start" (a Monday), "avg_mood", "count"}], oldest first."""
    return _weekly(_points(session, user_id, start, end), tz)


def trigger_mood(session: Session, user_id, start: datetime, end: datetime) -> list[dict]:
    """[{"key", "count", "avg_mood"}] from analysed journal entries, most frequent first."""
    return _triggers(_load(session, user_id, start, end, emotions=False))


def distribution(session: Session, user_id, start: datetime, end: datetime) -> dict[int, int]:
    """How many records fall on each mood level, 1 (lowest) to 5 (highest)."""
    return _distribution(_points(session, user_id, start, end))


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
        d["date"]: d["avg_mood"]
        for d in _daily(_points(session, user_id, utc_start, utc_end), tz)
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
    """{"avg_mood" (None without data), "count", "top_emotions"}."""
    return _summary(_load(session, user_id, start, end, triggers=False), top)


def compare_weeks(
    session: Session, user_id, tz: str | None = None, day: date | None = None
) -> dict:
    """This week (Monday to Sunday, containing `day`, default today) against the one before.

    {"this_week": {...}, "last_week": {...}, "mood_change": float | None}
    """
    monday = week_start(day or today(tz))
    this_start, this_end = range_bounds(monday, monday + timedelta(days=6), tz)
    last_start, _ = range_bounds(monday - timedelta(days=7), monday - timedelta(days=1), tz)

    both = _load(session, user_id, last_start, this_end, triggers=False)
    this_week = _summary(both.slice(this_start, this_end))
    last_week = _summary(both.slice(last_start, this_start))
    this_week["week_start"] = monday
    last_week["week_start"] = monday - timedelta(days=7)

    change = None
    if this_week["avg_mood"] is not None and last_week["avg_mood"] is not None:
        change = round(this_week["avg_mood"] - last_week["avg_mood"], 2)
    return {"this_week": this_week, "last_week": last_week, "mood_change": change}


def active_days(
    session: Session, user_id, start: datetime, end: datetime, tz: str | None = None
) -> set[date]:
    """Local days with at least one check-in or journal entry (analysed or not).

    Reads only the timestamps, two small index scans.
    """
    uid = as_uuid(user_id)
    days: set[date] = set()
    for model in (MoodEntry, JournalEntry):
        for (when,) in session.execute(
            sa.select(model.occurred_at).where(
                model.user_id == uid, model.occurred_at >= start, model.occurred_at < end)
        ):
            days.add(local(when, tz).date())
    return days


def streak_days(session: Session, user_id, tz: str | None = None, day: date | None = None,
                max_days: int = 366) -> int:
    """Days in a row with a record, ending on `day` (default today) or the day before."""
    day = day or today(tz)
    start, end = range_bounds(day - timedelta(days=max_days - 1), day, tz)
    days = active_days(session, user_id, start, end, tz)
    current = day if day in days else day - timedelta(days=1)
    streak = 0
    while current in days:
        streak += 1
        current -= timedelta(days=1)
    return streak


# ------------------------------------------------------------- page bundles


def period_bundle(
    session: Session, user_id, start: datetime, end: datetime, tz: str | None = None,
    top: int = 3,
) -> dict:
    """Every statistic for one period from a single load (three queries).

    {"counts": {"moods", "journal"}, "summary": {"avg_mood", "count", "top_emotions"},
     "emotion_frequency": [...], "trigger_mood": [...], "weekday_averages": [7 items],
     "daily_mood": [...], "weekly_trend": [...], "distribution": {1..5: n}}
    Each value has the same shape as the function of the same name.
    """
    snap = _load(session, user_id, start, end)
    return {
        "counts": _counts(snap),
        "summary": _summary(snap, top),
        "emotion_frequency": _emotion_frequency(snap),
        "trigger_mood": _triggers(snap),
        "weekday_averages": _weekdays(snap, tz),
        "daily_mood": _daily(snap, tz),
        "weekly_trend": _weekly(snap, tz),
        "distribution": _distribution(snap),
    }


def dashboard_bundle(
    session: Session,
    user_id,
    *,
    tz: str | None,
    week: tuple[datetime, datetime],
    month: tuple[datetime, datetime],
    trend: tuple[date, date],
    today_range: tuple[datetime, datetime],
    recent: int = 3,
) -> dict:
    """What the dashboard shows, in about ten queries whatever the history size.

    Ranges are passed in so the page decides what "week" and "month" mean.
    {"today_checkin": MoodEntry | None, "latest_checkin": MoodEntry | None,
     "recent_entries": [JournalEntry], "week": summary, "month": summary,
     "trend": daily_mood items for the trend days, "unread_notifications": int,
     "ai_consent": bool}
    """
    from .journal import list_entries
    from .moods import list_moods
    from .notifications import has_ai_consent, unread_count

    trend_start, trend_end = range_bounds(trend[0], trend[1], tz)
    start = min(week[0], month[0], trend_start)
    end = max(week[1], month[1], trend_end)
    snap = _load(session, user_id, start, end, triggers=False)

    latest = list_moods(session, user_id, limit=1)
    latest_checkin = latest[0] if latest else None
    today_checkin = None
    if latest_checkin is not None and today_range[0] <= as_utc(
        latest_checkin.occurred_at
    ) < today_range[1]:
        today_checkin = latest_checkin
    elif latest_checkin is not None:
        found = list_moods(session, user_id, start=today_range[0], end=today_range[1], limit=1)
        today_checkin = found[0] if found else None

    entries, _ = list_entries(session, user_id, limit=recent)
    return {
        "today_checkin": today_checkin,
        "latest_checkin": latest_checkin,
        "recent_entries": entries,
        "week": _summary(snap.slice(*week)),
        "month": _summary(snap.slice(*month)),
        "trend": _daily(snap.slice(trend_start, trend_end), tz),
        "unread_notifications": unread_count(session, user_id),
        "ai_consent": has_ai_consent(session, user_id),
    }
