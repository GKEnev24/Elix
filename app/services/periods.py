"""Turning the user's local days and periods into UTC ranges for the repositories."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from flask_login import current_user

from app.repositories._common import range_bounds, today, week_start


def user_tz() -> str:
    return getattr(current_user, "timezone", None) or "Europe/Sofia"


def local_today() -> date:
    return today(user_tz())


def day_range(start: date | None, end: date | None) -> tuple[datetime | None, datetime | None]:
    """UTC bounds for local days start..end (both included); a missing side stays open."""
    tz = user_tz()
    utc_start = range_bounds(start, start, tz)[0] if start else None
    utc_end = range_bounds(end, end, tz)[1] if end else None
    return utc_start, utc_end


def period_days(period: str, day: date | None = None) -> tuple[date, date]:
    """First and last local day of a period that ends today.

    day: today. week: the last 7 days. month: the last 30 days.
    """
    last = day or local_today()
    length = {"day": 1, "week": 7, "month": 30}[period]
    return last - timedelta(days=length - 1), last


def period_range(period: str, day: date | None = None) -> tuple[date, date, datetime, datetime]:
    first, last = period_days(period, day)
    start, end = range_bounds(first, last, user_tz())
    return first, last, start, end


def previous_range(period: str) -> tuple[datetime, datetime]:
    """The period of the same length right before the current one."""
    first, _ = period_days(period)
    length = {"day": 1, "week": 7, "month": 30}[period]
    prev_first = first - timedelta(days=length)
    return range_bounds(prev_first, first - timedelta(days=1), user_tz())


def this_monday() -> date:
    return week_start(local_today())
