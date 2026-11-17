"""Numbers for the dashboard, statistics and Mood Map, built on the stats repository.

Every figure describes what the user recorded. Links between activities and
mood are associations, never causes.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median

from app.extensions import db
from app.models import FACTOR_COLUMNS
from app.repositories import emotions as emotions_repo
from app.repositories import factors as factors_repo
from app.repositories import journal as journal_repo
from app.repositories import moods as moods_repo
from app.repositories import stats as stats_repo
from app.repositories._common import local, range_bounds
from app.schemas.stats import (
    ActivityLink,
    Correlation,
    EmotionChange,
    EmotionCount,
    PeriodSummary,
    TrendPoint,
    TriggerMood,
    WeekdayMood,
    WheelSlice,
)

from .api import user_id
from .periods import local_today, user_tz

MIN_GROUP_DAYS = 2
LINK_GAP = 0.25  # how much more (or less) often an emotion must show up to be listed


def emotion_counts(start: datetime, end: datetime, top: int | None = None) -> list[EmotionCount]:
    rows = stats_repo.emotion_frequency(db.session, user_id(), start, end)
    rows = rows[:top] if top else rows
    return [EmotionCount(**r) for r in rows]


def trigger_moods(start: datetime, end: datetime, top: int | None = None) -> list[TriggerMood]:
    rows = stats_repo.trigger_mood(db.session, user_id(), start, end)
    rows = rows[:top] if top else rows
    return [TriggerMood(**r) for r in rows]


def weekdays(start: datetime, end: datetime) -> list[WeekdayMood]:
    return [WeekdayMood(**r) for r in stats_repo.weekday_averages(db.session, user_id(), start, end, user_tz())]


def daily_trend(first: date, last: date) -> list[TrendPoint]:
    """One point per local day, empty days included (avg_mood null)."""
    start, end = range_bounds(first, last, user_tz())
    by_day = {d["date"]: d for d in stats_repo.daily_mood(db.session, user_id(), start, end, user_tz())}
    points = []
    day = first
    while day <= last:
        item = by_day.get(day)
        points.append(
            TrendPoint(start=day, avg_mood=item["avg_mood"] if item else None, count=item["count"] if item else 0)
        )
        day += timedelta(days=1)
    return points


def weekly_trend(first: date, last: date) -> list[TrendPoint]:
    start, end = range_bounds(first, last, user_tz())
    rows = stats_repo.weekly_trend(db.session, user_id(), start, end, user_tz())
    return [TrendPoint(start=r["week_start"], avg_mood=r["avg_mood"], count=r["count"]) for r in rows]


def period_summary(start: datetime, end: datetime) -> PeriodSummary:
    counts = stats_repo.total_entries(db.session, user_id(), start, end)
    summary = stats_repo.period_summary(db.session, user_id(), start, end, top=3)
    return PeriodSummary(
        entry_count=counts["journal"],
        checkin_count=counts["moods"],
        avg_mood=summary["avg_mood"],
        top_emotions=[EmotionCount(**e) for e in summary["top_emotions"]],
    )


def streak_days() -> int:
    """Days in a row, ending today (or yesterday), with at least one record."""
    today = local_today()
    start, end = range_bounds(today - timedelta(days=365), today, user_tz())
    days = {d["date"] for d in stats_repo.daily_mood(db.session, user_id(), start, end, user_tz())}
    # an empty journal entry (not analysed) still counts as writing that day
    for entry in journal_repo.entries_between(db.session, user_id(), start, end):
        days.add(local(entry.occurred_at, user_tz()).date())
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def _strength(r: float | None) -> str:
    if r is None:
        return "none"
    size = abs(r)
    if size < 0.1:
        return "none"
    if size < 0.3:
        return "weak"
    if size < 0.5:
        return "moderate"
    return "strong"


def correlations(first: date, last: date) -> list[Correlation]:
    rows = stats_repo.factor_mood_correlation(db.session, user_id(), first, last, user_tz())
    out = []
    for row in rows:
        r = row["r"]
        strength = _strength(r)
        direction = "none" if strength == "none" else ("positive" if r > 0 else "negative")
        out.append(Correlation(factor=row["factor"], r=r, days=row["days"], strength=strength, direction=direction))
    return out


# ------------------------------------------------------------------ mood map


def wheel(start: datetime, end: datetime) -> list[WheelSlice]:
    counts = stats_repo.emotion_frequency(db.session, user_id(), start, end)
    catalogue = {e.key: e for e in emotions_repo.list_emotions(db.session, user_id())}
    total = sum(c["count"] for c in counts) or 1
    slices = []
    for c in counts:
        emotion = catalogue.get(c["key"])
        if emotion is None:
            continue  # a custom emotion that was deleted since
        slices.append(
            WheelSlice(
                key=c["key"], count=c["count"], avg_intensity=c["avg_intensity"],
                share=round(c["count"] / total, 3), valence=emotion.valence, color=emotion.color,
            )
        )
    return slices


def emotion_changes(current: list[WheelSlice], prev_start: datetime, prev_end: datetime) -> list[EmotionChange]:
    before = {c["key"]: c["count"] for c in stats_repo.emotion_frequency(db.session, user_id(), prev_start, prev_end)}
    now = {s.key: s.count for s in current}
    keys = set(before) | set(now)
    changes = [
        EmotionChange(key=k, current=now.get(k, 0), previous=before.get(k, 0), delta=now.get(k, 0) - before.get(k, 0))
        for k in keys
    ]
    changes.sort(key=lambda c: (-abs(c.delta), c.key))
    return [c for c in changes if c.delta != 0]


def _emotions_by_day(start: datetime, end: datetime) -> dict[date, set[str]]:
    tz = user_tz()
    days: dict[date, set[str]] = defaultdict(set)
    for entry in moods_repo.list_moods(db.session, user_id(), start=start, end=end, limit=100_000):
        for link in entry.emotions:
            days[local(entry.occurred_at, tz).date()].add(link.emotion.key)
    for entry in journal_repo.entries_between(db.session, user_id(), start, end):
        for link in entry.shown_emotions:
            days[local(entry.occurred_at, tz).date()].add(link.emotion.key)
    return days


def activity_links(first: date, last: date, limit: int = 8) -> list[ActivityLink]:
    """Emotions that show up clearly more (or less) often on days with a high factor value.

    A day is "high" when the factor is above that user's median for the period.
    """
    start, end = range_bounds(first, last, user_tz())
    emotions_on = _emotions_by_day(start, end)
    rows = [r for r in factors_repo.factors_range(db.session, user_id(), first, last) if r.date in emotions_on]

    links: list[tuple[float, ActivityLink]] = []
    for factor, column in FACTOR_COLUMNS.items():
        values = [(r.date, getattr(r, column)) for r in rows if getattr(r, column) is not None]
        if len(values) < 2 * MIN_GROUP_DAYS:
            continue
        middle = median(v for _, v in values)
        high = [d for d, v in values if v > middle]
        low = [d for d, v in values if v <= middle]
        if len(high) < MIN_GROUP_DAYS or len(low) < MIN_GROUP_DAYS:
            continue
        all_keys = set().union(*(emotions_on[d] for d, _ in values))
        for key in all_keys:
            rate_high = sum(key in emotions_on[d] for d in high) / len(high)
            rate_low = sum(key in emotions_on[d] for d in low) / len(low)
            gap = rate_high - rate_low
            if abs(gap) >= LINK_GAP:
                links.append(
                    (
                        abs(gap),
                        ActivityLink(
                            factor=factor, emotion=key, days=len(values),
                            note="more_often" if gap > 0 else "less_often",
                        ),
                    )
                )
    links.sort(key=lambda item: -item[0])
    return [link for _, link in links[:limit]]
