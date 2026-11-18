"""Profile, change password, delete account."""

from flask import Blueprint, session
from flask_login import current_user, login_required, logout_user

from app.extensions import db
from app.repositories import account as account_repo
from app.schemas.auth import (
    ChangePasswordIn,
    DeleteAccountIn,
    ProfileUpdateIn,
    UserOut,
)
from app.schemas.common import OkOut
from app.services import accounts
from app.services.api import api_error, body, send

bp = Blueprint("account", __name__, url_prefix="/api/account")


@bp.get("/profile")
@login_required
def get_profile():
    return send(accounts.user_out(current_user))


@bp.patch("/profile")
@login_required
def update_profile():
    data = body(ProfileUpdateIn)
    changes = data.model_dump(exclude_unset=True)
    if "timezone" in changes and not accounts.is_timezone(changes["timezone"] or ""):
        raise api_error("invalid_timezone", 400, {"timezone": "unknown time zone"})
    for required in ("display_name", "language", "timezone"):
        if required in changes and changes[required] is None:
            del changes[required]  # these columns are required, null leaves them as they are

    user = current_user._get_current_object()
    for field, value in changes.items():
        setattr(user, field, value)
    db.session.commit()
    out: UserOut = accounts.user_out(user)
    return send(out)


@bp.post("/change-password")
@login_required
def change_password():
    data = body(ChangePasswordIn)
    user = current_user._get_current_object()
    if not accounts.password_matches(user, data.current_password):
        raise api_error("wrong_password", 403, {"current_password": "wrong password"})
    user.password_hash = accounts.hash_password(data.new_password)
    db.session.commit()
    return send(OkOut())


@bp.delete("")
@login_required
def delete_account():
    data = body(DeleteAccountIn)
    user = current_user._get_current_object()
    if not accounts.password_matches(user, data.password):
        raise api_error("wrong_password", 403, {"password": "wrong password"})
    user_id = user.id
    logout_user()
    session.clear()
    account_repo.delete_user(db.session, user_id)
    db.session.commit()
    return send(OkOut())
