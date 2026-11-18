"""/api/experiments: small personal trials, ticked off day by day."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from .common import Schema

ExperimentStatus = Literal["active", "done", "stopped"]


class ExperimentSuggestion(Schema):
    key: str
    title: str
    description: str
    why: str = ""
    factor: str  # what to watch: "mood" or a daily factor key
    days: int = 7
    days_per_week: int = 7


class ExperimentSuggestionsOut(Schema):
    items: list[ExperimentSuggestion]


class ExperimentDayOut(Schema):
    date: dt.date
    done: bool
    future: bool


class GroupOut(Schema):
    count: int
    avg_mood: float | None  # 1-5, like a check-in


class ExperimentResultOut(Schema):
    """An association over the experiment's days, never a cause."""

    enough_data: bool
    days_needed: int  # in each group before anything is concluded
    with_: GroupOut = Field(alias="with", serialization_alias="with")
    without: GroupOut
    metric: str  # what the experiment watched
    difference: float | None = None  # on the watched metric, only with enough data
    text: str


class ExperimentOut(Schema):
    id: UUID
    title: str
    description: str
    status: ExperimentStatus
    target: str
    start_date: dt.date
    end_date: dt.date
    days: list[ExperimentDayOut]
    result: ExperimentResultOut | None = None


class ExperimentsOut(Schema):
    """GET /api/experiments and page_data.experiments on /experiments."""

    suggestions: list[ExperimentSuggestion]
    active: list[ExperimentOut]
    done: list[ExperimentOut]


class ExperimentStartIn(Schema):
    suggestion: Annotated[str, Field(min_length=1, max_length=60)]


class ExperimentDayIn(Schema):
    done: bool


class ExperimentDayPostIn(Schema):
    date: dt.date
    done: bool
