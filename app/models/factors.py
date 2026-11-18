from __future__ import annotations

import uuid
from datetime import date as date_type

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from .base import IdMixin, Model, TimestampMixin, in_list, json_list, user_fk
from .catalog import EXAM_PERIODS


def _scale(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(
        f"{column} IS NULL OR {column} BETWEEN 1 AND 5", name=f"ck_daily_factors_{column}"
    )


class DailyFactors(IdMixin, TimestampMixin, Model):
    """What the day was like. One row per user per day, every value optional."""

    __tablename__ = "daily_factors"
    __table_args__ = (
        # also the (user_id, date) index
        sa.UniqueConstraint("user_id", "date", name="uq_daily_factors_user_date"),
        sa.CheckConstraint(in_list("exam_period", EXAM_PERIODS), name="ck_daily_factors_exam_period"),
        _scale("sleep_quality"),
        _scale("school_work"),
        _scale("social"),
        _scale("stress_level"),
        sa.CheckConstraint(
            "sleep_hours IS NULL OR sleep_hours BETWEEN 0 AND 24",
            name="ck_daily_factors_sleep_hours",
        ),
        sa.CheckConstraint(
            "physical_activity_min IS NULL OR physical_activity_min BETWEEN 0 AND 1440",
            name="ck_daily_factors_physical_activity_min",
        ),
        sa.CheckConstraint(
            "free_time_min IS NULL OR free_time_min BETWEEN 0 AND 1440",
            name="ck_daily_factors_free_time_min",
        ),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    date: Mapped[date_type] = mapped_column(sa.Date, nullable=False)
    sleep_quality: Mapped[int | None] = mapped_column(sa.SmallInteger)
    sleep_hours: Mapped[float | None] = mapped_column(sa.Float)
    school_work: Mapped[int | None] = mapped_column(sa.SmallInteger)
    physical_activity_min: Mapped[int | None] = mapped_column(sa.SmallInteger)
    social: Mapped[int | None] = mapped_column(sa.SmallInteger)
    free_time_min: Mapped[int | None] = mapped_column(sa.SmallInteger)
    stress_level: Mapped[int | None] = mapped_column(sa.SmallInteger)
    events: Mapped[list[str]] = json_list()
    achievements: Mapped[list[str]] = json_list()
    # school pressure that day: none, a test, an exam, or the matura
    exam_period: Mapped[str] = mapped_column(
        sa.String(10), nullable=False, default="none", server_default="none"
    )


# catalogue factor key -> column name, for the ones that are numbers
FACTOR_COLUMNS = {
    "sleep_quality": "sleep_quality",
    "sleep_hours": "sleep_hours",
    "school_work": "school_work",
    "physical_activity": "physical_activity_min",
    "social": "social",
    "free_time": "free_time_min",
    "stress_level": "stress_level",
}
