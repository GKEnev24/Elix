"""The personal safety plan: read and save. Only the owner ever sees it."""

from flask import Blueprint
from flask_login import login_required

from app.extensions import db
from app.repositories import safety as safety_repo
from app.schemas.safety import SafetyPlanIn, SafetyPlanOut
from app.services.api import body, send, user_id

bp = Blueprint("safety", __name__, url_prefix="/api/safety-plan")


@bp.get("")
@login_required
def get_plan():
    return send(SafetyPlanOut(**safety_repo.plan_dict(safety_repo.get_plan(db.session, user_id()))))


@bp.put("")
@login_required
def save_plan():
    data = body(SafetyPlanIn)
    parts = data.model_dump(exclude_none=True, mode="json")
    plan = safety_repo.save_plan(db.session, user_id(), parts)
    db.session.commit()
    return send(SafetyPlanOut(**safety_repo.plan_dict(plan)))
