"""HTML pages. The templates live in app/templates.

Signed-in pages are rendered with their data already in them: the same view
functions the JSON API uses (app/services/views.py) build it, it is passed to
the template under `page_data`, and base.html also writes it into
<script type="application/json" id="page-data"> so the page script starts
without a second request. No page waits for the AI model: AI parts come from
stored results or are fetched by the script after load.
"""

import os
from datetime import date
from uuid import UUID

from flask import Blueprint, abort, make_response, redirect, render_template, request
from flask_login import current_user, login_required
from pydantic import BaseModel

from app.errors import ApiError
from app.extensions import db
from app.repositories import notifications as notifications_repo
from app.schemas.journal import JournalListQuery
from app.schemas.moods import MoodListQuery
from app.services import ai_results, views
from app.services.api import validate
from app.services.periods import local_today

bp = Blueprint("pages", __name__)

LANG_COOKIE = "elix_lang"
LANGUAGES = ("bg", "en")
ONE_YEAR = 60 * 60 * 24 * 365
FIRST_PAGE = 20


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


@bp.get("/help")
def help_page():
    """The user guide, open to everyone; the texts come from app/i18n/<lang>/help.json."""
    return render_template("help.html")


@bp.get("/lang/<code>")
def set_language(code: str):
    if code not in LANGUAGES:
        abort(404)
    response = make_response(redirect(safe_next(request.args.get("next"))))
    response.set_cookie(LANG_COOKIE, code, max_age=ONE_YEAR, samesite="Lax")
    return response


# ---------- signed-in users only ----------


def _json(value):
    """Response models become the same JSON the API sends; everything else stays as it is."""
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", by_alias=True)
    return value


def _render(template: str, data: dict, **context):
    page_data = {key: _json(value) for key, value in data.items()}
    # settings rows may have been created with their defaults while building the data
    db.session.commit()
    return render_template(
        template,
        page_data=page_data,
        unread_notifications=notifications_repo.unread_count(db.session, current_user.id),
        **context,
    )


def _stored_summary(period: str):
    if not views.privacy().ai_consent:
        return None
    return ai_results.stored_summary(period)


def _stored_recommendations():
    if not views.privacy().ai_consent:
        return None
    out = views.stored_recommendations().model_dump(mode="json")
    out["needs_refresh"] = ai_results.recommendations_need_refresh()
    return out


def _insights():
    """Insight cards with stored or template wording; a page never waits for the model."""
    from app.schemas.stats import InsightsOut
    from app.services import insight_cards

    return InsightsOut.model_validate(insight_cards.page_insights())


def _period(default: str, allowed: tuple[str, ...]) -> str:
    period = request.args.get("period", default)
    return period if period in allowed else default


@bp.get("/dashboard")
@login_required
def dashboard():
    return _render(
        "dashboard.html",
        {
            "dashboard": views.dashboard(),
            "next_exam": views.next_exam(),  # null when nothing is coming up in 60 days
            # the last stored weekly summary (never the model); null without AI consent
            "summary": _stored_summary("week"),
        },
    )


@bp.get("/mood")
@login_required
def mood():
    month = request.args.get("month")
    try:
        calendar = views.mood_calendar(month)
    except ApiError:
        calendar = views.mood_calendar(None)
    return _render(
        "mood.html",
        {
            "moods": views.moods(_list_query(MoodListQuery, ("from", "to", "emotion"))[0]),
            "calendar": calendar,
            "emotions": views.emotions(),
            "school_events": views.school_events(calendar.month),
        },
    )


def _list_query(model, keys: tuple[str, ...]):
    """Filters from the address bar; anything invalid is dropped."""
    raw = {k: v for k, v in request.args.items() if v and k in keys}
    try:
        return validate(model, {**raw, "limit": FIRST_PAGE}), raw
    except ApiError:
        return model(limit=FIRST_PAGE), {}


@bp.get("/journal")
@login_required
def journal():
    q, _ = _list_query(JournalListQuery, ("q", "from", "to", "emotion", "activity", "cursor"))
    try:
        journal_page = views.journal_list(q)
    except ApiError:  # an unknown cursor: start from the newest entries
        journal_page = views.journal_list(JournalListQuery(limit=FIRST_PAGE))
    return _render(
        "journal.html",
        {"emotions": views.emotions(), "privacy": views.privacy(), "journal": journal_page},
    )


@bp.get("/journal/<entry_id>")
@login_required
def journal_entry(entry_id: str):
    try:
        UUID(entry_id)
        entry = views.journal_entry(entry_id)
    except (ValueError, ApiError):
        abort(404)
    return _render(
        "journal_entry.html",
        {"entry": entry, "emotions": views.emotions(), "privacy": views.privacy()},
        entry_id=entry_id,
    )


@bp.get("/analysis")
@login_required
def analysis():
    return _render(
        "analysis.html",
        {
            "privacy": views.privacy(),
            # stored summaries only; the script asks for new ones when needs_refresh is true
            "summary_week": _stored_summary("week"),
            "summary_month": _stored_summary("month"),
        },
    )


@bp.get("/stats")
@login_required
def stats():
    period = _period("week", ("day", "week", "month"))
    return _render(
        "stats.html",
        {
            "emotions": views.emotions(),
            "overview": views.stats_overview(period),
            "trend": views.stats_trend(period),
            "compare_weeks": views.stats_compare_weeks(),
            "correlations": views.stats_correlations("month"),
            "insights": _insights(),
        },
    )


@bp.get("/mood-map")
@login_required
def mood_map():
    period = _period("month", ("week", "month"))
    return _render("mood_map.html", {"emotions": views.emotions(), "moodmap": views.mood_map(period)})


@bp.get("/activities")
@login_required
def activities():
    day = local_today()
    raw = request.args.get("date")
    if raw:
        try:
            day = min(date.fromisoformat(raw), local_today())
        except ValueError:
            pass
    return _render(
        "activities.html",
        {
            "factors": views.factors_day(day),
            "correlations": views.stats_correlations("month"),
            "goals": views.goals(),
            # the saved ones only, never the model; none without AI consent
            "recommendations": _stored_recommendations(),
        },
    )


@bp.get("/settings")
@login_required
def settings():
    return _render(
        "settings.html",
        {
            "user": views.profile(),
            "privacy": views.privacy(),
            "notification_settings": views.notification_settings(),
            "notifications": views.notifications(),
        },
    )


@bp.get("/safety-plan")
@login_required
def safety_plan():
    from app.repositories import safety as safety_repo

    return _render("safety_plan.html", {"safety_plan": safety_repo.plan_dict(safety_repo.get_plan(db.session, current_user.id))})


@bp.get("/experiments")
@login_required
def experiments_page():
    from app.services import experiments as experiments_service

    # ?try=<key> is read by the page script to highlight a suggestion
    return _render("experiments.html", {"experiments": experiments_service.overview()})


@bp.get("/privacy")
@login_required
def privacy_page():
    return _render("privacy.html", {"summary": views.privacy_summary()})


@bp.get("/assistant")
@login_required
def assistant():
    return _render("assistant.html", {"conversations": views.conversations(), "privacy": views.privacy()})


# ---------- installable app (PWA) ----------
# Frontend writes app/static/manifest.webmanifest, app/static/sw.js and
# templates/offline.html; they are served from the site root so the service
# worker may control every page.


def _static_file(name: str, mimetype: str):
    from flask import current_app, send_from_directory

    folder = current_app.static_folder or ""
    if not os.path.isfile(os.path.join(folder, name)):
        abort(404)
    response = send_from_directory(folder, name, mimetype=mimetype, max_age=0)
    # always ask again (cheap 304 with the ETag), so an update reaches every browser
    response.headers["Cache-Control"] = "no-cache"
    return response


@bp.get("/manifest.webmanifest")
def manifest():
    return _static_file("manifest.webmanifest", "application/manifest+json")


@bp.get("/sw.js")
def service_worker():
    response = _static_file("sw.js", "text/javascript")
    response.headers["Service-Worker-Allowed"] = "/"
    return response


@bp.get("/offline")
def offline():
    """The page the service worker shows without a connection. No user data."""
    from flask import g
    from jinja2 import TemplateNotFound

    from app.extensions import login_manager

    # Render as an anonymous visitor without reading the session: with strict session
    # protection, a request from the service worker (other User-Agent) would otherwise
    # end the user's session.
    g._login_user = login_manager.anonymous_user()
    try:
        response = make_response(render_template("offline.html"))
    except TemplateNotFound:
        abort(404)
    # it holds nothing private, so the worker and the browser may keep it
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response
