"""HTML pages. The templates live in app/templates."""

from uuid import UUID

from flask import Blueprint, abort, make_response, redirect, render_template, request
from flask_login import current_user, login_required

bp = Blueprint("pages", __name__)

LANG_COOKIE = "elix_lang"
LANGUAGES = ("bg", "en")
ONE_YEAR = 60 * 60 * 24 * 365


def safe_next(target: str | None, fallback: str = "/") -> str:
    """Only local paths are allowed as a redirect target."""
    if not target or not target.startswith("/"):
        return fallback
    if target.startswith("//") or "\\" in target or "\n" in target or "\r" in target:
        return fallback
    return target


# ---------- open to everyone ----------


@bp.get("/")
def index():
    return render_template("index.html")


def _guest_page(template: str, **context):
    # someone already signed in has no use for the sign-in pages
    if current_user.is_authenticated:
        return redirect("/dashboard")
    return render_template(template, **context)


@bp.get("/register")
def register():
    return _guest_page("register.html")


@bp.get("/login")
def login():
    return _guest_page("login.html", next=safe_next(request.args.get("next"), "/dashboard"))


@bp.get("/forgot-password")
def forgot_password():
    return _guest_page("forgot_password.html")


@bp.get("/reset-password/<token>")
def reset_password(token: str):
    return render_template("reset_password.html", token=token)


@bp.get("/lang/<code>")
def set_language(code: str):
    if code not in LANGUAGES:
        abort(404)
    response = make_response(redirect(safe_next(request.args.get("next"))))
    response.set_cookie(LANG_COOKIE, code, max_age=ONE_YEAR, samesite="Lax")
    return response


# ---------- signed-in users only ----------


def _page(rule: str, template: str, endpoint: str):
    @login_required
    def view():
        return render_template(template)

    bp.add_url_rule(rule, endpoint, view)


_page("/dashboard", "dashboard.html", "dashboard")
_page("/mood", "mood.html", "mood")
_page("/analysis", "analysis.html", "analysis")
_page("/mood-map", "mood_map.html", "mood_map")
_page("/assistant", "assistant.html", "assistant")
_page("/journal", "journal.html", "journal")
_page("/stats", "stats.html", "stats")
_page("/activities", "activities.html", "activities")
_page("/settings", "settings.html", "settings")


@bp.get("/journal/<entry_id>")
@login_required
def journal_entry(entry_id: str):
    try:
        UUID(entry_id)
    except ValueError:
        abort(404)
    return render_template("journal_entry.html", entry_id=entry_id)
