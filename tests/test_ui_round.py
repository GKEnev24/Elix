"""New screens: experiments, privacy, offline, insights, exam countdown, school
events, and the installable-app files. AI-made texts come from stubbed page data."""

import json
from markupsafe import escape as markup_escape
import re
from pathlib import Path

import pytest
from flask import render_template

from app import i18n

from .test_ui_base import make_app

STATIC = Path(i18n.__file__).parent.parent / "static"
RAW_KEY = re.compile(rf">\s*(?:{'|'.join(i18n.load_messages('bg'))})\.[A-Za-z_.]+\s*<")

INSIGHTS = {
    "items": [
        {
            "text": "Better sleep goes together with a calmer mood.",
            "days": 21,
            "confidence": "ok",
            "evidence": {"with": {"count": 12, "avg_mood": 3.9}, "without": {"count": 9, "avg_mood": 3.1}},
        }
    ],
    "days_needed": 7,
}
EXPERIMENTS = {
    "suggestions": [{"key": "walk", "title": "A 10-minute walk", "description": "After school"}],
    "active": [
        {
            "id": "e1",
            "title": "A 10-minute walk",
            "description": None,
            "status": "active",
            "start_date": "2026-11-16",
            "end_date": "2026-11-22",
            "days": [{"date": "2026-11-16", "done": True, "future": False}, {"date": "2026-11-20", "done": False, "future": True}],
            "result": {"enough_data": False, "days_needed": 3, "with": {"count": 1, "avg_mood": 4.0}, "without": {"count": 0, "avg_mood": None}},
        }
    ],
    "done": [],
}


def render(template, page_data=None, signed_in=True, locale="bg", **context):
    app = make_app(signed_in)

    @app.get("/show")
    def show():
        if page_data is not None:
            context["page_data"] = page_data
            context["unread_notifications"] = 0
        return render_template(template, **context)

    client = app.test_client()
    client.set_cookie(i18n.COOKIE_NAME, locale)
    return client.get("/show").get_data(as_text=True)


def visible(html):
    return html.split('id="i18n-data"')[0]


@pytest.mark.parametrize("locale", i18n.LOCALES)
def test_experiments_page_draws_suggestions_days_and_result(locale):
    html = render("experiments.html", {"experiments": EXPERIMENTS}, locale=locale)
    assert 'data-accept="walk"' in html
    assert 'data-day="2026-11-16" checked' in html
    assert "disabled" in html  # the future day
    assert i18n.t("experiments.result.notEnough", locale, count=3) in html
    assert not RAW_KEY.search(visible(html))


@pytest.mark.parametrize("locale", i18n.LOCALES)
def test_privacy_page_lists_stored_data(locale):
    summary = {
        "counts": {"moods": 4, "journal": 2, "daily_factors": 1},
        "ai": {"local": True, "model": "gemma3:4b", "consent": True},
        "app_lock": {"enabled": False, "relock_minutes": 5},
        "export_url": "/api/privacy/export",
    }
    html = render("privacy.html", {"summary": summary}, locale=locale)
    assert i18n.t("privacy.stored.moods", locale) in html
    assert "gemma3:4b" in html
    assert i18n.t("privacy.stored.daily_factors", locale) in html
    assert i18n.t("privacy.lock.turnOn", locale) in html and 'id="pin-field">' in html
    assert not RAW_KEY.search(visible(html))


@pytest.mark.parametrize("locale", i18n.LOCALES)
def test_offline_page_stands_alone(locale):
    html = render("offline.html", signed_in=False, locale=locale)
    assert str(markup_escape(i18n.t("common.offline.title", locale))) in html
    assert "page-data" not in html and "csrf-token" not in html
    assert "<script>" not in html and "<script type=\"module\"" not in html


def test_dashboard_shows_the_exam_and_stats_show_insights():
    dashboard_html = render("dashboard.html", {"next_exam": {"title": "Maths", "date": "2026-11-25", "days_left": 7}})
    assert "Maths" in dashboard_html
    assert i18n.t("dashboard.exam.inDays", "bg", count=7) in dashboard_html
    # the insights moved off the dashboard to keep it short; they are on the stats page
    stats_html = render("stats.html", {"insights": INSIGHTS})
    assert "Better sleep goes together" in stats_html
    assert i18n.t("stats.insights.confidence.ok", "bg") in stats_html


def test_insights_empty_state_is_honest():
    html = render("stats.html", {"insights": {"items": [], "days_needed": 7}}, locale="en")
    assert i18n.t("stats.insights.emptyTitle", "en") in html


def test_insight_wording_never_says_causes():
    for locale in i18n.LOCALES:
        texts = json.dumps(i18n.load_messages(locale)["stats"]["insights"], ensure_ascii=False).lower()
        texts += json.dumps(i18n.load_messages(locale)["experiments"], ensure_ascii=False).lower()
        assert "causes it" not in texts.replace("not what causes it", "")
        assert "причинява" not in texts.replace("не какво го причинява", "").replace("не значи, че едното причинява", "")


def test_calendar_marks_school_events():
    calendar = {"month": "2026-11", "days": []}
    events = {"items": [{"id": "s1", "date": "2026-11-20", "kind": "exam", "title": "Maths", "note": None}, {"id": "s2", "date": "2026-11-21", "kind": "matura", "title": "BEL", "note": None}]}
    html = render("mood.html", {"calendar": calendar, "school_events": events})
    assert "cal-event cal-event-exam" in html and "cal-event cal-event-matura" in html
    assert 'data-id="s1"' in html


def test_floating_check_in_only_for_signed_in_users():
    assert 'id="quick-fab"' in render("dashboard.html", {})
    assert 'id="quick-fab"' not in render("index.html", signed_in=False)


def test_manifest_and_head_links():
    manifest = json.loads((STATIC / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["name"] == "Elix" and manifest["display"] == "standalone"
    for icon in manifest["icons"]:
        assert (STATIC / icon["src"].removeprefix("/static/")).exists()
    html = render("index.html", signed_in=False)
    assert 'rel="manifest" href="/manifest.webmanifest"' in html


def test_service_worker_never_caches_api_or_pages():
    sw = (STATIC / "sw.js").read_text(encoding="utf-8")
    assert 'startsWith("/api/")' in sw
    # pages are never fetched or stored by the worker; offline they get /offline
    assert 'caches.match("/offline")' in sw
    assert "fetch(request).catch(() => caches.match(\"/offline\"))" not in sw
    assert "cache.put" not in sw  # nothing fetched at run time is stored
    shell = re.search(r"const SHELL = \[(.*?)\];", sw).group(1)
    assert all(p.startswith('"/static/') or p == '"/offline"' for p in [s.strip() for s in shell.split(",")])


def test_app_lock_runs_on_every_signed_in_page():
    app_js = (STATIC / "js" / "app.js").read_text(encoding="utf-8")
    lock_js = (STATIC / "js" / "app-lock.js").read_text(encoding="utf-8")
    assert "startAppLock()" in app_js
    assert '"/privacy/unlock"' in lock_js and "inert" in lock_js


@pytest.mark.parametrize("locale", i18n.LOCALES)
@pytest.mark.parametrize("signed_in", [True, False])
def test_help_page_has_every_section_and_the_crisis_numbers(locale, signed_in):
    html = render("help.html", signed_in=signed_in, locale=locale)
    for section in i18n.load_messages(locale)["help"]["sections"]:
        assert f'id="{section["id"]}"' in html
    assert "116 111" in html and "112" in html
    assert not RAW_KEY.search(visible(html))
