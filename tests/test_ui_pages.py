"""Every page template renders in both languages with nothing left untranslated."""

import re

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
