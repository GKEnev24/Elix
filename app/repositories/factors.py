"""Daily factors (sleep, school load, activity...): one row per user per day."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import FACTOR_COLUMNS, DailyFactors
from app.models.catalog import EXAM_PERIODS

from ._common import as_uuid

_LIST_FIELDS = ("events", "achievements")


def get_factors(session: Session, user_id, day: date) -> DailyFactors | None:
    return session.scalar(
        sa.select(DailyFactors).where(
            DailyFactors.user_id == as_uuid(user_id), DailyFactors.date == day
        )
    )


def upsert_factors(session: Session, user_id, day: date, values: Mapping) -> DailyFactors:
    """Create or update the day. Keys are the catalogue factor keys.

    Only the given keys change; a value of None clears that factor.
    """
    row = get_factors(session, user_id, day)
    if row is None:
        row = DailyFactors(user_id=as_uuid(user_id), date=day)
        session.add(row)
    for key, value in values.items():
        if key in FACTOR_COLUMNS:
            setattr(row, FACTOR_COLUMNS[key], value)
        elif key in _LIST_FIELDS:
            setattr(row, key, list(value or []))
        elif key == "exam_period":
            value = value or "none"
            if value not in EXAM_PERIODS:
                raise ValueError(value)
            row.exam_period = value
        else:
            raise KeyError(key)
    session.flush()
    return row


def factors_range(session: Session, user_id, start: date, end: date) -> list[DailyFactors]:
    """Days from start to end, both included, oldest first."""
    return list(
        session.scalars(
            sa.select(DailyFactors)
            .where(
                DailyFactors.user_id == as_uuid(user_id),
                DailyFactors.date >= start,
                DailyFactors.date <= end,
            )
            .order_by(DailyFactors.date)
        )
    )


def delete_factors(session: Session, user_id, day: date) -> bool:
    row = get_factors(session, user_id, day)
    if row is None:
        return False
    session.delete(row)
    session.flush()
    return True


def factors_dict(row: DailyFactors) -> dict:
    """The row with catalogue keys, ready for JSON."""
    data = {key: getattr(row, column) for key, column in FACTOR_COLUMNS.items()}
    data["events"] = list(row.events or [])
    data["achievements"] = list(row.achievements or [])
    return data
