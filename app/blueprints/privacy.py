"""Privacy settings, data export and data deletion."""

import json
from datetime import UTC, datetime

from flask import Blueprint, Response
from flask_login import current_user, login_required

from app.extensions import db
from app.repositories import account as account_repo
from app.repositories import notifications as settings_repo
from app.schemas.auth import DeleteDataIn, PrivacyOut, PrivacyUpdateIn
from app.schemas.common import OkOut
from app.services import accounts
from app.services.api import api_error, body, send, user_id

bp = Blueprint("privacy", __name__, url_prefix="/api/privacy")


def _privacy_out() -> PrivacyOut:
    row = settings_repo.get_privacy(db.session, user_id())
    return PrivacyOut(
        ai_consent=row.ai_consent,
        consent_at=row.consent_at,
        profile_visibility=row.profile_visibility,
        analytics_opt_in=row.analytics_opt_in,
    )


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
