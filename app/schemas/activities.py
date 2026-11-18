"""/api/activities: one record of daily factors per user per day."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from .common import Scale, Schema

Minutes = Annotated[int, Field(ge=0, le=1440)]
TextItems = Annotated[list[Annotated[str, Field(min_length=1, max_length=120)]], Field(max_length=10)]


class FactorsIn(Schema):
    """PUT /api/activities?date=YYYY-MM-DD replaces the day's record."""

    sleep_quality: Scale | None = None
    sleep_hours: Annotated[float, Field(ge=0, le=24)] | None = None
    school_work: Scale | None = None  # load, 1 light to 5 heavy
    physical_activity: Minutes | None = None
    social: Scale | None = None
    free_time: Minutes | None = None
    stress_level: Scale | None = None
    events: TextItems = []
    achievements: TextItems = []
    exam_period: Literal["none", "test", "exam", "matura"] = "none"  # school pressure that day


class FactorsOut(FactorsIn):
    date: date
    exists: bool = True  # false: nothing saved for this day yet


class FactorsRangeOut(Schema):
    """GET /api/activities/range?from&to, only days that have a record."""

    date_from: date
    date_to: date
    items: list[FactorsOut]
