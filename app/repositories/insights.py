"""Raw evidence for plain-language insights, each with its sample size.

Numbers only: the AI or the page words them. Every comparison is an
association between days, never a cause. A comparison counts as
"enough_data" only when each compared group has MIN_SAMPLE_DAYS days.
Days are local days; "mood" is the day's average on the -2..2 scale.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from sqlalchemy.orm import Session

from app.models import FACTOR_COLUMNS
from app.models.catalog import MIN_SAMPLE_DAYS

from ._common import range_bounds, today

LOW_MOOD = -0.5  # a day at or below this average counts as a low day
TEST_KINDS = ("test", "exam", "matura")

# (group name, lowest value included, highest value excluded)
SLEEP_GROUPS = (("low", 0, 6), ("ok", 6, 8), ("high", 8, 25))
STRESS_GROUPS = (("low", 1, 3), ("medium", 3, 4), ("high", 4, 6))
EXERCISE_GROUPS = (("none", 0, 10), ("some", 10, 30), ("active", 30, 1441))


def _avg(values) -> float | None:
    values = list(values)
    return round(sum(values) / len(values), 2) if values else None


class _Days:
    """One load of a user's days: mood per day and the daily factors rows."""

    def __init__(self, session: Session, user_id, start: date, end: date, tz: str | None):
        from .factors import factors_range
        from .stats import _daily, _load

        utc_start, utc_end = range_bounds(start, end, tz)
        snap = _load(session, user_id, utc_start, utc_end, emotions=False, triggers=True)
        self.tz = tz
        self.mood = {d["date"]: d["avg_mood"] for d in _daily(snap, tz)}
        self.factors = {row.date: row for row in factors_range(session, user_id, start, end)}
        self.triggers: dict[date, set[str]] = defaultdict(set)
        from ._common import local
        for when, key, _ in snap.triggers:
            self.triggers[local(when, tz).date()].add(key)
        self.start, self.end = start, end

    def factor(self, key: str) -> dict[date, float]:
        column = FACTOR_COLUMNS[key]
        return {
            d: float(getattr(row, column))
            for d, row in self.factors.items()
            if getattr(row, column) is not None
        }


def _grouped(days: _Days, factor: str, groups) -> dict:
    values = days.factor(factor)
    out = []
    for name, low, high in groups:
        moods = [days.mood[d] for d, v in values.items() if low <= v < high and d in days.mood]
        out.append({"group": name, "from": low, "to": high, "n": len(moods),
                    "avg_mood": _avg(moods), "enough_data": len(moods) >= MIN_SAMPLE_DAYS})
    usable = [g for g in out if g["enough_data"]]
    first, last = out[0], out[-1]
    both = first["enough_data"] and last["enough_data"]
    return {
        "factor": factor,
        "n": sum(g["n"] for g in out),
        "groups": out,
        # highest group's mood minus lowest group's, only with enough days in both
        "difference": round(last["avg_mood"] - first["avg_mood"], 2) if both else None,
        "enough_data": len(usable) >= 2,
        "kind": "association",
    }


def _mood_by_sleep(days: _Days) -> dict:
    return _grouped(days, "sleep_hours", SLEEP_GROUPS)


def _mood_by_stress(days: _Days) -> dict:
    return _grouped(days, "stress_level", STRESS_GROUPS)


def _mood_by_exercise(days: _Days) -> dict:
    return _grouped(days, "physical_activity", EXERCISE_GROUPS)


def _factor_gaps(days: _Days) -> list[dict]:
    rows = []
    for factor in FACTOR_COLUMNS:
        values = {d: v for d, v in days.factor(factor).items() if d in days.mood}
        if not values:
            rows.append({"factor": factor, "threshold": None, "n_low": 0, "n_high": 0,
                         "avg_low": None, "avg_high": None, "difference": None,
                         "enough_data": False})
            continue
        threshold = median(values.values())
        low = [days.mood[d] for d, v in values.items() if v <= threshold]
        high = [days.mood[d] for d, v in values.items() if v > threshold]
        enough = len(low) >= MIN_SAMPLE_DAYS and len(high) >= MIN_SAMPLE_DAYS
        rows.append({
            "factor": factor, "threshold": threshold, "n_low": len(low), "n_high": len(high),
            "avg_low": _avg(low), "avg_high": _avg(high),
            "difference": round(_avg(high) - _avg(low), 2) if enough else None,
            "enough_data": enough,
        })
    return rows


def _weekdays(days: _Days) -> dict:
    by_day: dict[int, list[float]] = defaultdict(list)
    for d, mood in days.mood.items():
        by_day[d.weekday()].append(mood)
    groups = [{"weekday": w, "n": len(by_day[w]), "avg_mood": _avg(by_day[w]),
               "enough_data": len(by_day[w]) >= MIN_SAMPLE_DAYS} for w in range(7)]
    usable = [g for g in groups if g["enough_data"]]
    best = max(usable, key=lambda g: g["avg_mood"]) if len(usable) >= 2 else None
    worst = min(usable, key=lambda g: g["avg_mood"]) if len(usable) >= 2 else None
    return {
        "n": len(days.mood), "groups": groups,
        "best_weekday": best["weekday"] if best else None,
        "worst_weekday": worst["weekday"] if worst else None,
        "difference": round(best["avg_mood"] - worst["avg_mood"], 2) if best else None,
        "enough_data": len(usable) >= 2, "kind": "association",
    }


def _low_day_triggers(days: _Days, top: int = 3) -> dict:
    low_days = [d for d, mood in days.mood.items() if mood <= LOW_MOOD]
    counts: dict[str, int] = defaultdict(int)
    for d in low_days:
        for key in days.triggers.get(d, ()):
            counts[key] += 1
    n = len(low_days)
    items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top]
    return {
        "n": n, "low_mood_at_or_below": LOW_MOOD,
        "triggers": [{"key": k, "days": c, "share": round(c / n, 2)} for k, c in items],
        "enough_data": n >= MIN_SAMPLE_DAYS, "kind": "association",
    }


def _trend(days: _Days, day: date, span: int = 14) -> dict:
    recent = [m for d, m in days.mood.items() if day - timedelta(days=span - 1) <= d <= day]
    before = [m for d, m in days.mood.items()
              if day - timedelta(days=2 * span - 1) <= d <= day - timedelta(days=span)]
    enough = len(recent) >= MIN_SAMPLE_DAYS and len(before) >= MIN_SAMPLE_DAYS
    return {
        "span_days": span,
        "recent": {"n": len(recent), "avg_mood": _avg(recent)},
        "previous": {"n": len(before), "avg_mood": _avg(before)},
        "change": round(_avg(recent) - _avg(before), 2) if enough else None,
        "enough_data": enough,
    }


def _before_tests(days: _Days, event_days: list[date], days_before: int = 7) -> dict:
    window = set()
    for event in event_days:
        for i in range(1, days_before + 1):
            window.add(event - timedelta(days=i))
    stress = days.factor("stress_level")
    in_mood = [m for d, m in days.mood.items() if d in window]
    out_mood = [m for d, m in days.mood.items() if d not in window and d not in event_days]
    in_stress = [v for d, v in stress.items() if d in window]
    out_stress = [v for d, v in stress.items() if d not in window and d not in event_days]
    enough = len(in_mood) >= MIN_SAMPLE_DAYS and len(out_mood) >= MIN_SAMPLE_DAYS
    return {
        "events": len(event_days), "days_before": days_before,
        "before": {"n": len(in_mood), "avg_mood": _avg(in_mood), "avg_stress": _avg(in_stress)},
        "other": {"n": len(out_mood), "avg_mood": _avg(out_mood), "avg_stress": _avg(out_stress)},
        "mood_difference": round(_avg(in_mood) - _avg(out_mood), 2) if enough else None,
        "stress_difference": (round(_avg(in_stress) - _avg(out_stress), 2)
                              if enough and in_stress and out_stress else None),
        "enough_data": enough, "kind": "association",
    }


def _test_days(session, user_id, start: date, end: date, days: _Days) -> list[date]:
    from .school import events_between

    found = {e.date for e in events_between(session, user_id, start, end + timedelta(days=7))
             if e.kind in TEST_KINDS}
    found |= {d for d, row in days.factors.items() if row.exam_period != "none"}
    return sorted(found)


# ------------------------------------------------------------ public API


def mood_by_sleep(session: Session, user_id, start: date, end: date, tz: str | None = None) -> dict:
    """Mood on low (<6 h), ok (6-8 h) and high (8+ h) sleep days."""
    return _mood_by_sleep(_Days(session, user_id, start, end, tz))


def mood_by_stress(session: Session, user_id, start: date, end: date, tz: str | None = None) -> dict:
    """Mood on low (1-2), medium (3) and high (4-5) stress days."""
    return _mood_by_stress(_Days(session, user_id, start, end, tz))


def mood_by_exercise(session: Session, user_id, start: date, end: date, tz: str | None = None) -> dict:
    """Mood on days with no (<10 min), some (10-29) and active (30+) exercise."""
    return _mood_by_exercise(_Days(session, user_id, start, end, tz))


def factor_mood_gaps(session: Session, user_id, start: date, end: date, tz: str | None = None) -> list[dict]:
    """Per numeric factor, split at its median: [{"factor", "threshold", "n_low", "n_high",
    "avg_low", "avg_high", "difference" (high - low, None without enough data), "enough_data"}]."""
    return _factor_gaps(_Days(session, user_id, start, end, tz))


def mood_by_weekday(session: Session, user_id, start: date, end: date, tz: str | None = None) -> dict:
    """7 weekday groups (0 = Monday) with best and worst weekday and their difference."""
    return _weekdays(_Days(session, user_id, start, end, tz))


def low_day_triggers(session: Session, user_id, start: date, end: date, tz: str | None = None,
                     top: int = 3) -> dict:
    """Most common triggers on low-mood days, with the share of low days each appears on."""
    return _low_day_triggers(_Days(session, user_id, start, end, tz), top)


def recent_trend(session: Session, user_id, tz: str | None = None, day: date | None = None,
                 span: int = 14) -> dict:
    """The last `span` days against the `span` days before them."""
    day = day or today(tz)
    days = _Days(session, user_id, day - timedelta(days=2 * span - 1), day, tz)
    return _trend(days, day, span)


def mood_before_tests(session: Session, user_id, start: date, end: date, tz: str | None = None,
                      days_before: int = 7) -> dict:
    """Mood and stress in the days before tests, exams and the matura against other days.

    Test days come from school events and from the exam_period daily factor.
    """
    days = _Days(session, user_id, start, end, tz)
    return _before_tests(days, _test_days(session, user_id, start, end, days), days_before)


def insights_bundle(session: Session, user_id, tz: str | None = None, day: date | None = None,
                    days: int = 90) -> dict:
    """Every insight above for the last `days` days, from one load.

    {"period": (start, end), "min_days", "sleep", "stress", "exercise", "factor_gaps",
     "weekdays", "low_day_triggers", "trend", "before_tests"}
    """
    day = day or today(tz)
    start = day - timedelta(days=days - 1)
    loaded = _Days(session, user_id, min(start, day - timedelta(days=27)), day, tz)
    return {
        "period": (start, day),
        "min_days": MIN_SAMPLE_DAYS,
        "sleep": _mood_by_sleep(loaded),
        "stress": _mood_by_stress(loaded),
        "exercise": _mood_by_exercise(loaded),
        "factor_gaps": _factor_gaps(loaded),
        "weekdays": _weekdays(loaded),
        "low_day_triggers": _low_day_triggers(loaded),
        "trend": _trend(loaded, day),
        "before_tests": _before_tests(loaded, _test_days(session, user_id, start, day, loaded)),
    }
