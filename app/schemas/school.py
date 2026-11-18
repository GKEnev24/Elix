"""/api/school-events: tests, exams and deadlines on the calendar."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from .common import Schema

SchoolEventKind = Literal["test", "exam", "matura", "deadline", "other"]
Title = Annotated[str, Field(min_length=1, max_length=120)]
Note = Annotated[str, Field(max_length=500)]


class SchoolEventIn(Schema):
    date: dt.date
    kind: SchoolEventKind
    title: Title
    note: Note | None = None


class SchoolEventUpdateIn(Schema):
    date: dt.date | None = None
    kind: SchoolEventKind | None = None
    title: Title | None = None
    note: Note | None = None


class SchoolEventOut(Schema):
    id: UUID
    date: dt.date
    kind: SchoolEventKind
    title: str
    note: str | None = None


class SchoolEventListOut(Schema):
    items: list[SchoolEventOut]


class NextExamOut(Schema):
    """The next test, exam or matura, for the countdown card."""

    id: UUID
    title: str
    kind: SchoolEventKind
    date: dt.date
    days_left: int  # 0 = today
