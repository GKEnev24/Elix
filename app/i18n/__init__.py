"""Translations for templates and scripts.

Texts live in ``app/i18n/<locale>/<namespace>.json`` and are read as
``t("journal.title")``. Call ``init_app(app)`` once from the app factory.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

LOCALES = ("bg", "en")
DEFAULT_LOCALE = "bg"
COOKIE_NAME = "elix_lang"

_ROOT = Path(__file__).parent


@lru_cache(maxsize=None)
def load_messages(locale: str) -> dict[str, Any]:
    """All namespaces of one locale merged into a single dict."""
    merged: dict[str, Any] = {}
    for path in sorted((_ROOT / locale).glob("*.json")):
        merged[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return merged


def is_locale(value: str | None) -> bool:
    return value in LOCALES


def get_locale() -> str:
    """Cookie first, then the browser's language, then Bulgarian."""
    try:
        from flask import has_request_context, request
    except ImportError:  # the loader is also usable without Flask
        return DEFAULT_LOCALE

    if not has_request_context():
        return DEFAULT_LOCALE
    chosen = request.cookies.get(COOKIE_NAME)
    if is_locale(chosen):
        return chosen
    return request.accept_languages.best_match(LOCALES) or DEFAULT_LOCALE


def _lookup(messages: dict[str, Any], key: str) -> Any:
    node: Any = messages
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def t(key: str, locale: str | None = None, **variables: Any) -> str:
    """Text for ``key`` in the current locale; ``{name}`` gaps are filled from ``variables``.

    A key missing in the current locale falls back to the default one, and a
    key missing everywhere is returned as it is, so a gap is easy to spot.
    """
    locale = locale if is_locale(locale) else get_locale()
    text = _lookup(load_messages(locale), key)
    if not isinstance(text, str) and locale != DEFAULT_LOCALE:
        text = _lookup(load_messages(DEFAULT_LOCALE), key)
    if not isinstance(text, str):
        return key
    for name, value in variables.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def js_messages(locale: str | None = None) -> dict[str, Any]:
    """Everything the scripts need; the base template puts it in ``window.I18N``."""
    return load_messages(locale if is_locale(locale) else get_locale())


def current_year() -> int:
    from datetime import date

    return date.today().year


def init_app(app) -> None:
    """Make ``t``, ``get_locale``, ``js_messages`` and ``LOCALES`` available in templates."""
    app.jinja_env.globals.update(
        t=t,
        get_locale=get_locale,
        js_messages=js_messages,
        current_year=current_year,
        LOCALES=LOCALES,
    )
