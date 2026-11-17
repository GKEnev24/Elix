"""Every page template renders in both languages with nothing left untranslated."""

import re
from pathlib import Path

import pytest
from flask import render_template

from app import i18n

from .test_ui_base import make_app

# template, context, shown to signed-in users, a text key that must be on the page
PAGES = [
    ("index.html", {}, False, "landing.howTitle"),
    ("login.html", {"next": "/dashboard"}, False, "auth.login.submit"),
    ("register.html", {}, False, "auth.register.submit"),
    ("forgot_password.html", {}, False, "auth.forgot.submit"),
    ("reset_password.html", {"token": "abcdefghijkl"}, False, "auth.reset.submit"),
    ("dashboard.html", {}, True, "dashboard.checkin.title"),
    ("mood.html", {}, True, "mood.calendar.title"),
    ("journal.html", {}, True, "journal.new"),
    ("journal_entry.html", {"entry_id": "abc"}, True, "journal.entry.back"),
    ("analysis.html", {}, True, "analysis.run"),
    ("mood_map.html", {}, True, "moodmap.wheel"),
    ("assistant.html", {}, True, "assistant.note"),
    ("stats.html", {}, True, "stats.export"),
    ("activities.html", {}, True, "wellbeing.breathe.title"),
    ("settings.html", {}, True, "settings.danger.open"),
]

NAMESPACES = "|".join(i18n.load_messages("bg"))
RAW_KEY = re.compile(rf">\s*(?:{NAMESPACES})\.[A-Za-z_.]+\s*<")


@pytest.mark.parametrize("locale", i18n.LOCALES)
@pytest.mark.parametrize("template,context,signed_in,key", PAGES)
def test_page_renders(locale, template, context, signed_in, key):
    app = make_app(signed_in)

    @app.get("/show")
    def show():
        return render_template(template, **context)

    client = app.test_client()
    client.set_cookie(i18n.COOKIE_NAME, locale)
    response = client.get("/show")
    html = response.get_data(as_text=True)
    visible = html.split('id="i18n-data"')[0]

    assert response.status_code == 200
    assert i18n.t(key, locale=locale) in visible
    assert visible.count("<h1") == 1
    assert not RAW_KEY.search(visible)
    # no inline scripts or handlers, so a strict script policy works
    assert not re.search(r"\son[a-z]+=", visible)
    assert not re.search(r"<script(?![^>]*\bsrc=)(?![^>]*application/json)", html)


def test_reset_page_carries_the_token():
    app = make_app(False)

    @app.get("/show")
    def show():
        return render_template("reset_password.html", token='abc"<x>defghij')

    html = app.test_client().get("/show").get_data(as_text=True)
    assert 'data-token="abc&#34;&lt;x&gt;defghij"' in html


STATIC = Path(i18n.__file__).parent.parent / "static" / "js"
KEY_CALL = re.compile(r"""\bt\(\s*["']([a-zA-Z_]+\.[A-Za-z0-9_.]+)["']""")


def test_every_text_key_used_in_scripts_exists():
    missing = []
    for path in STATIC.rglob("*.js"):
        for key in KEY_CALL.findall(path.read_text(encoding="utf-8")):
            for locale in i18n.LOCALES:
                if i18n.t(key, locale=locale) == key:
                    missing.append(f"{path.name}: {key} ({locale})")
    assert not missing, missing


def test_scripts_never_put_text_in_inner_html():
    for path in STATIC.rglob("*.js"):
        code = path.read_text(encoding="utf-8")
        assert not re.search(r"\.(innerHTML|outerHTML)\s*=|insertAdjacentHTML|document\.write", code), path.name


def test_no_mock_layer_or_fixed_hosts():
    assert not (STATIC / "mock.js").exists()
    pattern = re.compile(r"localhost|127\.0\.0\.1|https?://(?!www\.w3\.org/2000/svg)")
    roots = [STATIC, STATIC.parent / "css", STATIC.parent.parent / "templates"]
    for root in roots:
        for path in root.rglob("*.*"):
            assert not pattern.search(path.read_text(encoding="utf-8")), path.name
