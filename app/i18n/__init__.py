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


# ---------------------------------------------------------------- formatting
# Server-rendered dates and numbers look exactly like the ones the scripts
# make with Intl, so nothing changes when a script redraws a part of the page.

DEFAULT_TZ = "Europe/Sofia"


def _user_tz():
    from zoneinfo import ZoneInfo

    name = DEFAULT_TZ
    try:
        from flask_login import current_user

        name = getattr(current_user, "timezone", None) or DEFAULT_TZ
    except Exception:  # outside a request or without Flask-Login
        pass
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo(DEFAULT_TZ)


def _as_datetime(value):
    from datetime import date, datetime, timezone

    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    else:
        text = str(value)
        if len(text) == 10:  # a plain date "2026-11-17"
            return datetime.fromisoformat(text)
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(_user_tz())


def _month(n: int, short: bool) -> str:
    names = load_messages(get_locale())["common"]["months" + ("Short" if short else "")]
    return names[n - 1]


def format_date(value, style: str = "long") -> str:
    """long: "17 ноември 2026 г." / "17 November 2026"; short: "17.11" / "17 Nov"; month: "ноември 2026 г."."""
    moment = _as_datetime(value)
    if moment is None:
        return ""
    bg = get_locale() == "bg"
    if style == "short":
        return f"{moment.day}.{moment.month:02d}" if bg else f"{moment.day} {_month(moment.month, True)}"
    if style == "month":
        return f"{_month(moment.month, False)} {moment.year} г." if bg else f"{_month(moment.month, False)} {moment.year}"
    return f"{moment.day} {_month(moment.month, False)} {moment.year}" + (" г." if bg else "")


def format_datetime(value) -> str:
    """ "17.11, 16:16" / "17 Nov, 16:16", like formatDateTime() in static/js/i18n.js."""
    moment = _as_datetime(value)
    if moment is None:
        return ""
    return f"{format_date(moment, 'short')}, {moment.hour:02d}:{moment.minute:02d}"


def format_number(value, digits: int = 1) -> str:
    if value is None:
        return "–"
    text = f"{round(float(value), digits):.{digits}f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if get_locale() == "bg" else text


def mood_five(score) -> str:
    """A mood score from -2..2 shown on the 1..5 scale people read."""
    return "–" if score is None else format_number(float(score) + 3)


def emotion_name(key: str, emotions=None) -> str:
    """Translated built-in name, or the user's own name for "custom:<id>"."""
    if not key:
        return ""
    if not key.startswith("custom:"):
        return t(f"emotions.emotion.{key}")
    for item in (emotions or {}).get("items", []) if isinstance(emotions, dict) else emotions or []:
        if item.get("key") == key:
            return item.get("name") or key
    return key


def emotion_color(key: str, emotions=None) -> str:
    from app.models.catalog import EMOTION_COLORS

    if key in EMOTION_COLORS:
        return EMOTION_COLORS[key]
    for item in (emotions or {}).get("items", []) if isinstance(emotions, dict) else emotions or []:
        if item.get("key") == key:
            return item.get("color") or "#8e86f2"
    return "#8e86f2"


def today_iso() -> str:
    """Today in the user's time zone, "YYYY-MM-DD"."""
    from datetime import datetime

    return datetime.now(_user_tz()).date().isoformat()


def wheel_paths(slices, size: int = 320) -> list[dict]:
    """SVG paths for the emotion wheel, the same geometry as drawWheel() in mood_map.js.

    Each slice's angle follows its share, its length the average intensity.
    """
    import math

    c = size / 2
    inner = 58
    total = sum(s.get("share", 0) for s in slices) or 1
    gap = 0.025 if len(slices) > 1 else 0
    angle = -math.pi / 2
    out = []

    def point(r, a):
        return c + r * math.cos(a), c + r * math.sin(a)

    for s in slices:
        sweep = s.get("share", 0) / total * math.pi * 2
        outer = inner + 14 + (c - inner - 22) * min(5, s.get("avg_intensity", 0)) / 5
        a0 = angle + gap / 2
        a1 = angle + max(sweep - gap / 2, gap)
        large = 1 if a1 - a0 > math.pi else 0
        x0, y0 = point(outer, a0)
        x1, y1 = point(outer, a1)
        x2, y2 = point(inner, a1)
        x3, y3 = point(inner, a0)
        d = (f"M{x0:.2f} {y0:.2f} A{outer:.2f} {outer:.2f} 0 {large} 1 {x1:.2f} {y1:.2f} "
             f"L{x2:.2f} {y2:.2f} A{inner} {inner} 0 {large} 0 {x3:.2f} {y3:.2f} Z")
        out.append({"d": d, "slice": s})
        angle += sweep
    return out


def init_app(app) -> None:
    """Template helpers: ``t``, locale, formatting and emotion names."""
    app.jinja_env.globals.update(
        t=t,
        get_locale=get_locale,
        js_messages=js_messages,
        current_year=current_year,
        LOCALES=LOCALES,
        emotion_name=emotion_name,
        emotion_color=emotion_color,
        mood_five=mood_five,
        today_iso=today_iso,
        wheel_paths=wheel_paths,
    )
    app.jinja_env.filters.update(
        date=format_date,
        datetime=format_datetime,
        num=format_number,
    )
