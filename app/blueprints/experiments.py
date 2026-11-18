"""Experiments: try a small change for a week and see what goes together with it."""

from datetime import date

from flask import Blueprint
from flask_login import login_required

from app.extensions import db
from app.repositories import experiments as experiments_repo
from app.schemas.common import OkOut
from app.schemas.experiments import (
    ExperimentDayIn,
    ExperimentDayPostIn,
    ExperimentStartIn,
    ExperimentSuggestionsOut,
)
from app.services import experiments as service
from app.services.api import api_error, body, send, user_id
from app.services.periods import local_today

bp = Blueprint("experiments", __name__, url_prefix="/api/experiments")


@bp.get("")
@login_required
def overview():
    return send(service.overview())


@bp.get("/suggestions")
@login_required
def suggestions():
    """Nothing is stored until the user starts one."""
    return send(ExperimentSuggestionsOut(items=service.suggestions()))


@bp.post("")
@login_required
def start():
    data = body(ExperimentStartIn)
    row = service.start(data.suggestion)
    db.session.commit()
    return send(service.experiment_out(service.get_row(str(row.id))), 201)


@bp.get("/<experiment_id>")
@login_required
def get_one(experiment_id: str):
    return send(service.experiment_out(service.get_row(experiment_id)))


@bp.get("/<experiment_id>/result")
@login_required
def result(experiment_id: str):
    return send(service.result(service.get_row(experiment_id)))


@bp.post("/<experiment_id>/stop")
@login_required
def stop(experiment_id: str):
    service.get_row(experiment_id)
    experiments_repo.cancel_experiment(db.session, user_id(), experiment_id)
    db.session.commit()
    return send(service.experiment_out(service.get_row(experiment_id)))


@bp.delete("/<experiment_id>")
@login_required
def delete(experiment_id: str):
    service.get_row(experiment_id)
    experiments_repo.delete_experiment(db.session, user_id(), experiment_id)
    db.session.commit()
    return send(OkOut())


def _mark(experiment_id: str, day: date, done: bool):
    service.get_row(experiment_id)
    if day > local_today():
        raise api_error("invalid_input", 400, {"date": "cannot be in the future"})
    try:
        experiments_repo.set_experiment_day(db.session, user_id(), experiment_id, day, done)
    except ValueError:
        db.session.rollback()
        raise api_error("invalid_input", 400, {"date": "outside the experiment"}) from None
    db.session.commit()
    return send(service.experiment_out(service.get_row(experiment_id)))


@bp.put("/<experiment_id>/days/<day>")
@login_required
def mark_day(experiment_id: str, day: str):
    data = body(ExperimentDayIn)
    try:
        parsed = date.fromisoformat(day)
    except ValueError:
        raise api_error("invalid_input", 400, {"date": "use YYYY-MM-DD"}) from None
    return _mark(experiment_id, parsed, data.done)


@bp.post("/<experiment_id>/days")
@login_required
def mark_day_post(experiment_id: str):
    data = body(ExperimentDayPostIn)
    return _mark(experiment_id, data.date, data.done)
