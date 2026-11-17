"""Helpers shared by the repositories."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_TZ = "Europe/Sofia"


class NotFound(LookupError):
    """The row does not exist or belongs to another user."""


class UnknownEmotion(ValueError):
    """An emotion key that is neither built-in nor one of the user's own."""


def as_uuid(value: uuid.UUID | str) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def zone(tz: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(tz or DEFAULT_TZ)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def as_utc(value: datetime) -> datetime:
    """Datetimes come back naive from sqlite; they are always stored in UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def local(value: datetime, tz: str | None) -> datetime:
    return as_utc(value).astimezone(zone(tz))


def day_start(day: date, tz: str | None) -> datetime:
    """Midnight of a local day, as a UTC datetime."""
    return datetime.combine(day, time.min, tzinfo=zone(tz)).astimezone(UTC)


def range_bounds(start: date, end: date, tz: str | None) -> tuple[datetime, datetime]:
    """UTC [from, to) covering the local days start..end, both included."""
    return day_start(start, tz), day_start(end + timedelta(days=1), tz)


def today(tz: str | None) -> date:
    return datetime.now(zone(tz)).date()


def week_start(day: date) -> date:
    """The Monday of the week."""
    return day - timedelta(days=day.weekday())
