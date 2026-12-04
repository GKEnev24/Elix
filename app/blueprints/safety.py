"""The personal safety plan: read and save. Only the owner ever sees it."""

from flask import Blueprint, g
from flask_login import current_user, login_required

from app.ai import crisis
from app.errors import ApiError
from app.i18n import t

from app.extensions import db
from app.repositories import safety as safety_repo
from app.schemas.safety import SafetyPlanIn, SafetyPlanOut
from app.services.api import body, send, user_id

bp = Blueprint("safety", __name__, url_prefix="/api/safety-plan")


# The signed-in user's safe and warning phrases apply to every crisis check in the
# request (analysis, chat, check-in and mood notes). Read from the database only if a
# check actually runs.
# The user is looked up only then too: touching the session on every request (the
# service worker, static files) must not change it.
@bp.before_app_request
def _use_personal_words():
    def load():
        if not current_user.is_authenticated:
            return (), ()
        plan = safety_repo.get_plan(db.session, current_user.id)
        return (plan.safe_words or [], plan.warning_words or []) if plan else ((), ())

    g._crisis_words_token = crisis.set_personal_words(load)


@bp.teardown_app_request
def _forget_personal_words(_exc=None):
    token = g.pop("_crisis_words_token", None)
    if token is not None:
        try:
            crisis.reset_personal_words(token)
        except ValueError:  # set in another context; nothing to undo here
            pass


@bp.get("")
@login_required
def get_plan():
    return send(SafetyPlanOut(**safety_repo.plan_dict(safety_repo.get_plan(db.session, user_id()))))


@bp.put("")
@login_required
def save_plan():
    data = body(SafetyPlanIn)
    parts = data.model_dump(exclude_none=True, mode="json")
    for phrase in parts.get("safe_words", []):
        if crisis.safe_phrase_problem(phrase):
            # a safe phrase that is only a crisis phrase would hide real messages
            raise ApiError("safe_word_too_short", t("safety.safeTooShort", phrase=phrase))
    plan = safety_repo.save_plan(db.session, user_id(), parts)
    db.session.commit()
    return send(SafetyPlanOut(**safety_repo.plan_dict(plan)))
