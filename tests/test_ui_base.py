"""The translations and the page frame, checked without the rest of the app."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import Flask, render_template_string

from app import i18n

APP_DIR = Path(i18n.__file__).parent.parent

PAGE = '{% extends "base.html" %}{% block content %}<h1>{{ t("common.appName") }}</h1>{% endblock %}'


def flatten(node, prefix=""):
    keys = set()
    for name, value in node.items():
        path = f"{prefix}{name}"
        if isinstance(value, dict):
            keys |= flatten(value, path + ".")
        else:
            keys.add(path)
    return keys


def make_app(signed_in: bool) -> Flask:
    app = Flask(
        "ui_test",
        template_folder=str(APP_DIR / "templates"),
        static_folder=str(APP_DIR / "static"),
    )
    app.secret_key = "test"
    i18n.init_app(app)

    @app.context_processor
    def user():
        return {"current_user": SimpleNamespace(is_authenticated=signed_in)}

    @app.get("/page")
    def page():
        return render_template_string(PAGE, active="mood")

    return app


def test_both_locales_have_the_same_keys():
    bg = flatten(i18n.load_messages("bg"))
    en = flatten(i18n.load_messages("en"))
    assert bg ^ en == set()


def test_no_empty_texts():
    for locale in i18n.LOCALES:
        messages = i18n.load_messages(locale)
        for key in flatten(messages):
            assert i18n.t(key, locale=locale).strip(), key


def test_t_fills_variables_and_keeps_unknown_keys():
    assert i18n.t("emotions.intensity", locale="en", value=3) == "Intensity 3 of 5"
    assert i18n.t("nothing.here", locale="en") == "nothing.here"


def test_locale_comes_from_cookie_then_browser():
    app = make_app(False)
    client = app.test_client()
    assert 'lang="bg"' in client.get("/page").get_data(as_text=True)
    assert 'lang="en"' in client.get(
        "/page", headers={"Accept-Language": "en-GB,en;q=0.9"}
    ).get_data(as_text=True)
    client.set_cookie(i18n.COOKIE_NAME, "bg")
    assert 'lang="bg"' in client.get(
        "/page", headers={"Accept-Language": "en"}
    ).get_data(as_text=True)


@pytest.mark.parametrize("locale", i18n.LOCALES)
@pytest.mark.parametrize("signed_in", [False, True])
def test_frame_renders(locale, signed_in):
    client = make_app(signed_in).test_client()
    client.set_cookie(i18n.COOKIE_NAME, locale)
    response = client.get("/page?x=1")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert f'<html lang="{locale}">' in html
    assert i18n.t("common.skipToContent", locale=locale) in html
    assert i18n.t("common.disclaimer", locale=locale) in html
    assert 'id="i18n-data"' in html
    # the language switch comes back to the same page
    assert "/lang/en?next=/page%3Fx%3D1" in html
    # nothing is left untranslated
    assert "common." not in html.split('id="i18n-data"')[0]

    if signed_in:
        assert 'href="/mood" aria-current="page"' in html
        assert 'href="/journal"' not in html  # the journal has no tab
        assert i18n.t("common.nav.logout", locale=locale) in html
    else:
        assert 'href="/login"' in html
        assert 'class="tabbar"' not in html
