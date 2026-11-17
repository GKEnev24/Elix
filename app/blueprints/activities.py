"""Daily factors such as sleep, school load and activity: one record per user per day."""

from datetime import date, timedelta

from flask import Blueprint, request
from flask_login import login_required

from app.extensions import db
from app.repositories import factors as factors_repo
from app.schemas.activities import FactorsIn, FactorsOut, FactorsRangeOut
from app.services.api import api_error, body, send, user_id
from app.services.periods import local_today

bp = Blueprint("activities", __name__, url_prefix="/api/activities")

MAX_RANGE_DAYS = 366


def _date(name: str, default: date | None = None) -> date:
    raw = request.args.get(name)
    if not raw:
        if default is None:
            raise api_error("invalid_input", 400, {name: "required, YYYY-MM-DD"})
        return default
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise api_error("invalid_input", 400, {name: "use YYYY-MM-DD"}) from None


def _out(day: date, row) -> FactorsOut:
    if row is None:
        return FactorsOut(date=day, exists=False)
    return FactorsOut(date=day, exists=True, **factors_repo.factors_dict(row))


@bp.get("")
@login_required
def get_day():
    day = _date("date", local_today())
    return send(_out(day, factors_repo.get_factors(db.session, user_id(), day)))


@bp.put("")
@login_required
def put_day():
    day = _date("date", local_today())
    if day > local_today():
        raise api_error("invalid_input", 400, {"date": "cannot be in the future"})
    data = body(FactorsIn)
    # PUT replaces the whole day: fields left out are cleared
    row = factors_repo.upsert_factors(db.session, user_id(), day, data.model_dump())
    db.session.commit()
    return send(_out(day, row))


@bp.get("/range")
@login_required
def get_range():
    end = _date("to", local_today())
    start = _date("from", end - timedelta(days=29))
    if start > end or (end - start).days > MAX_RANGE_DAYS:
        raise api_error("invalid_input", 400, {"from": "from must be before to, at most one year"})
    rows = factors_repo.factors_range(db.session, user_id(), start, end)
    return send(FactorsRangeOut(date_from=start, date_to=end, items=[_out(r.date, r) for r in rows]))
