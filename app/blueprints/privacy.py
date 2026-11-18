"""Privacy settings, data export and data deletion."""

import json
from datetime import UTC, datetime

from flask import Blueprint, Response
from flask_login import current_user, login_required

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, limiter
from app.repositories import users as users_repo
from app.repositories import account as account_repo
from app.repositories import notifications as settings_repo
from app.schemas.auth import DeleteDataIn, PinCheckIn, PinClearIn, PinSetIn, PrivacyOut, PrivacyUpdateIn
from app.schemas.common import OkOut
from app.services import accounts
from app.services.api import api_error, body, send, user_id

bp = Blueprint("privacy", __name__, url_prefix="/api/privacy")


def _privacy_out() -> PrivacyOut:
    from app.services import views

    return views.privacy()


@bp.get("")
@login_required
def get_privacy():
    out = _privacy_out()
    db.session.commit()  # the row may just have been created with the defaults
    return send(out)


@bp.patch("")
@login_required
def update_privacy():
    data = body(PrivacyUpdateIn)
    if data.ai_consent is not None:
        settings_repo.set_ai_consent(db.session, user_id(), data.ai_consent)
    row = settings_repo.get_privacy(db.session, user_id())
    if data.profile_visibility is not None:
        row.profile_visibility = data.profile_visibility
    if data.analytics_opt_in is not None:
        row.analytics_opt_in = data.analytics_opt_in
    db.session.commit()
    return send(_privacy_out())


@bp.get("/export")
@login_required
def export_data():
    data = account_repo.export_user_data(db.session, user_id())
    data["exported_at"] = datetime.now(UTC).isoformat()
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    return Response(
        json.dumps(data, ensure_ascii=False, indent=2),
        mimetype="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="elix-data-{stamp}.json"',
            "Cache-Control": "no-store",
        },
    )


@bp.delete("/data")
@login_required
def delete_data():
    data = body(DeleteDataIn)
    if not accounts.password_matches(current_user, data.password):
        raise api_error("wrong_password", 403, {"password": "wrong password"})
    account_repo.delete_user_data(db.session, user_id())
    db.session.commit()
    return send(OkOut())


@bp.get("/summary")
@login_required
def summary():
    from app.services import views

    out = views.privacy_summary()
    db.session.commit()  # the privacy row may just have been created
    return send(out)


# ---------- app lock (a PIN screen for a shared device) ----------
# The PIN only hides the pages on this device; the session and the API stay as
# they are. Only its hash is stored.


@bp.post("/pin")
@login_required
@limiter.limit("10 per hour")
def set_pin():
    data = body(PinSetIn)
    if not accounts.password_matches(current_user, data.password):
        raise api_error("wrong_password", 403, {"password": "wrong password"})
    users_repo.set_pin_hash(db.session, user_id(), generate_password_hash(data.pin))
    db.session.commit()
    return send(OkOut())


@bp.delete("/pin")
@login_required
def clear_pin():
    data = body(PinClearIn)
    if not accounts.password_matches(current_user, data.password):
        raise api_error("wrong_password", 403, {"password": "wrong password"})
    users_repo.set_pin_hash(db.session, user_id(), None)
    db.session.commit()
    return send(OkOut())


@bp.post("/unlock")
@login_required
@limiter.limit("5 per minute; 30 per hour", key_func=lambda: f"user:{user_id()}", scope="pin")
def unlock():
    data = body(PinCheckIn)
    pin_hash = current_user.pin_hash
    if not pin_hash:
        return send(OkOut())  # no lock set
    if not check_password_hash(pin_hash, data.pin):
        raise api_error("wrong_pin", 403)
    return send(OkOut())
