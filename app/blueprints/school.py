"""Tests, exams and deadlines on the calendar."""

from datetime import date

from flask import Blueprint, request
from flask_login import login_required

from app.extensions import db
from app.repositories import NotFound
from app.repositories import school as school_repo
from app.schemas.common import OkOut
from app.schemas.school import SchoolEventIn, SchoolEventUpdateIn
from app.services import views
from app.services.api import api_error, body, send, user_id

bp = Blueprint("school", __name__, url_prefix="/api/school-events")


def _get(event_id: str):
    try:
        return school_repo.get_event(db.session, user_id(), event_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None


@bp.get("")
@login_required
def list_events():
    """?month=YYYY-MM (default this month), or ?from=YYYY-MM-DD&to=YYYY-MM-DD."""
    raw_from, raw_to = request.args.get("from"), request.args.get("to")
    if raw_from or raw_to:
        try:
            start = date.fromisoformat(raw_from) if raw_from else None
            end = date.fromisoformat(raw_to) if raw_to else None
        except ValueError:
            raise api_error("invalid_input", 400, {"from": "use YYYY-MM-DD"}) from None
        if not start or not end or start > end or (end - start).days > 400:
            raise api_error("invalid_input", 400, {"from": "give from and to, at most a year apart"})
        return send(views.school_events_between(start, end))
    return send(views.school_events(request.args.get("month") or None))


@bp.post("")
@login_required
def create_event():
    data = body(SchoolEventIn)
    row = school_repo.create_event(
        db.session, user_id(), day=data.date, kind=data.kind, title=data.title, note=data.note or None
    )
    db.session.commit()
    return send(views.school_event_out(row), 201)


@bp.patch("/<event_id>")
@login_required
def update_event(event_id: str):
    data = body(SchoolEventUpdateIn)
    _get(event_id)
    fields = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None or k == "note"}
    row = school_repo.update_event(db.session, user_id(), event_id, **fields)
    db.session.commit()
    return send(views.school_event_out(row))


@bp.delete("/<event_id>")
@login_required
def delete_event(event_id: str):
    _get(event_id)
    school_repo.delete_event(db.session, user_id(), event_id)
    db.session.commit()
    return send(OkOut())
