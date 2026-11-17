"""Register, login, logout and password reset."""

from flask import Blueprint, session
from flask_login import current_user, login_user, logout_user

from app.extensions import db, limiter
from app.schemas.auth import ForgotPasswordIn, LoginIn, MeOut, RegisterIn, ResetPasswordIn
from app.schemas.common import OkOut
from app.services import accounts
from app.services.api import api_error, body, send

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


@bp.post("/register")
@limiter.limit("10 per hour")
def register():
    data = body(RegisterIn)
    if accounts.find_by_email(data.email) is not None:
        raise api_error("email_taken", 409)

    user = accounts.create_user(
        email=data.email,
        password=data.password,
        display_name=data.display_name,
        language=data.language or _locale(),
    )
    db.session.commit()
    session.clear()
    login_user(user)
    return send(MeOut(user=accounts.user_out(user)), 201)


@bp.post("/login")
@limiter.limit("5 per minute; 30 per hour")
def login():
    data = body(LoginIn)
    user = accounts.authenticate(data.email, data.password)
    if user is None:
        # the same answer for an unknown email and a wrong password
        raise api_error("invalid_credentials", 401)
    out = MeOut(user=accounts.user_out(user))  # built first: a failure must not leave a half sign-in
    session.clear()
    login_user(user, remember=data.remember)
    return send(out)


@bp.post("/logout")
def logout():
    logout_user()
    session.clear()
    return send(OkOut())


@bp.get("/me")
def me():
    user = current_user if current_user.is_authenticated else None
    return send(MeOut(user=accounts.user_out(user) if user else None))


@bp.post("/forgot-password")
@limiter.limit("5 per hour")
def forgot_password():
    data = body(ForgotPasswordIn)
    user = accounts.find_by_email(data.email)
    if user is not None and user.is_active:
        token = accounts.create_reset_token(user)
        db.session.commit()
        accounts.send_reset_link(user, token)
    # always the same answer, so nobody can find out which emails have an account
    return send(OkOut(), 202)


@bp.post("/reset-password")
@limiter.limit("10 per hour")
def reset_password():
    data = body(ResetPasswordIn)
    if not accounts.use_reset_token(data.token, data.password):
        db.session.rollback()
        raise api_error("invalid_token", 400)
    db.session.commit()
    # signed out everywhere it matters here: the visitor signs in with the new password
    logout_user()
    session.clear()
    return send(OkOut())
