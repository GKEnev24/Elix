"""Tests, exams and deadlines on the user's calendar."""

from __future__ import annotations

from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import SchoolEvent

from ._common import NotFound, as_uuid

_EDITABLE = {"date", "kind", "title", "note"}


def create_event(
    session: Session, user_id, *, day: date, kind: str, title: str, note: str | None = None
) -> SchoolEvent:
    event = SchoolEvent(user_id=as_uuid(user_id), date=day, kind=kind, title=title, note=note)
    session.add(event)
    session.flush()
    return event


def get_event(session: Session, user_id, event_id) -> SchoolEvent:
    event = session.scalar(
        sa.select(SchoolEvent).where(
            SchoolEvent.id == as_uuid(event_id), SchoolEvent.user_id == as_uuid(user_id)
        )
    )
    if event is None:
        raise NotFound("school event")
    return event


def events_between(session: Session, user_id, start: date, end: date) -> list[SchoolEvent]:
    """Events from start to end, both included, by date."""
    return list(
        session.scalars(
            sa.select(SchoolEvent)
            .where(SchoolEvent.user_id == as_uuid(user_id), SchoolEvent.date >= start,
                   SchoolEvent.date <= end)
            .order_by(SchoolEvent.date, SchoolEvent.created_at)
        )
    )


def update_event(session: Session, user_id, event_id, **fields) -> SchoolEvent:
    """Change any of: date, kind, title, note."""
    unknown = set(fields) - _EDITABLE
    if unknown:
        raise KeyError(", ".join(sorted(unknown)))
    event = get_event(session, user_id, event_id)
    for key, value in fields.items():
        setattr(event, key, value)
    session.flush()
    return event


def delete_event(session: Session, user_id, event_id) -> None:
    session.delete(get_event(session, user_id, event_id))
    session.flush()
