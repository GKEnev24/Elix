"""Insight cards: numbers from the Database session's insights bundle, words from app.ai.

Every card states its sample size and only ever describes an association.
Pages use the fixed template wording (instant, no model call); GET /api/insights
may let the model rephrase, with the user's consent, and stores the result.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from app import ai
from app.extensions import db
from app.repositories import ai_cache as cache_repo
from app.repositories import insights as insights_repo

from . import ai_bridge
from .api import user_id
from .periods import local_today, user_tz

MAX_FACTOR_CARDS = 3
MIN_DIFFERENCE = 0.3  # smaller gaps on the -2..2 scale are not worth a card
FALLBACK_TTL = timedelta(minutes=10)
WEEKDAY_LABELS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


def _confidence(n_small: int, minimum: int, enough: bool) -> str:
    """By the smaller group: just over the minimum is "ok", three times it is "good"."""
    if not enough:
        return "low"
    return "good" if n_small >= 3 * minimum else "ok"


def _factor_cards(gaps: list[dict], minimum: int) -> list[dict]:
    cards = []
    for gap in gaps:
        if gap.get("avg_low") is None or gap.get("avg_high") is None:
            continue
        # the condition is the side with the lower mood
        low_is_worse = gap["avg_low"] <= gap["avg_high"]
        cond_avg, cond_n, other_avg, other_n = (
            (gap["avg_low"], gap["n_low"], gap["avg_high"], gap["n_high"])
            if low_is_worse
            else (gap["avg_high"], gap["n_high"], gap["avg_low"], gap["n_low"])
        )
        enough = bool(gap["enough_data"])
        difference = round(cond_avg - other_avg, 2) if enough else None
        if enough and abs(difference) < MIN_DIFFERENCE:
            continue
        cards.append(
            {
                "kind": "factor",
                "evidence": {
                    "n": cond_n + other_n,
                    "subject": gap["factor"],
                    "threshold": gap["threshold"],
                    "direction": "below" if low_is_worse else "above",
                    "min_needed": minimum,
                    "groups": [
                        {"label": "condition", "avg_mood": cond_avg, "n": cond_n},
                        {"label": "other days", "avg_mood": other_avg, "n": other_n},
                    ],
                    "difference": difference,
                },
                "confidence": _confidence(min(cond_n, other_n), minimum, enough),
                "enough_data": enough,
            }
        )
    # the clearest gaps first; cards without enough data after them
    cards.sort(key=lambda c: (not c["enough_data"], -abs(c["evidence"]["difference"] or 0)))
    return cards[:MAX_FACTOR_CARDS]


def _weekday_card(weekdays: dict, minimum: int) -> dict | None:
    worst = weekdays.get("worst_weekday")
    groups = [g for g in weekdays.get("groups", []) if g.get("avg_mood") is not None and g["n"]]
    if worst is None or len(groups) < 2:
        return None
    day = next((g for g in groups if g["weekday"] == worst), None)
    others = [g for g in groups if g["weekday"] != worst]
    if day is None or not others:
        return None
    other_n = sum(g["n"] for g in others)
    other_avg = round(sum(g["avg_mood"] * g["n"] for g in others) / other_n, 2)
    enough = bool(weekdays.get("enough_data")) and day["n"] >= minimum and other_n >= minimum
    difference = round(day["avg_mood"] - other_avg, 2) if enough else None
    if enough and abs(difference) < MIN_DIFFERENCE:
        return None
    return {
        "kind": "weekday",
        "evidence": {
            "n": day["n"] + other_n,
            "subject": str(worst),
            "min_needed": minimum,
            "groups": [
                {"label": WEEKDAY_LABELS[worst], "avg_mood": day["avg_mood"], "n": day["n"]},
                {"label": "other days", "avg_mood": other_avg, "n": other_n},
            ],
            "difference": difference,
        },
        "confidence": _confidence(min(day["n"], other_n), minimum, enough),
        "enough_data": enough,
    }


def _exam_week_card(before: dict, minimum: int) -> dict | None:
    """Mood (and stress) in the days before a test, exam or matura against the other days."""
    if not before or not before.get("events"):
        return None
    b, o = before.get("before") or {}, before.get("other") or {}
    if not b.get("n") and not o.get("n"):
        return None
    enough = bool(before.get("enough_data"))
    return {
        "kind": "exam_week",
        "evidence": {
            "n": (b.get("n") or 0) + (o.get("n") or 0),
            "min_needed": minimum,
            "days_before": before.get("days_before", 7),
            "groups": [
                {"label": "days before a test", "avg_mood": b.get("avg_mood"), "n": b.get("n") or 0},
                {"label": "other days", "avg_mood": o.get("avg_mood"), "n": o.get("n") or 0},
            ],
            "difference": before.get("mood_difference") if enough else None,
            "stress_difference": before.get("stress_difference") if enough else None,
        },
        "confidence": _confidence(min(b.get("n") or 0, o.get("n") or 0), minimum, enough),
        "enough_data": enough,
    }


def build_cards() -> tuple[list[dict], int]:
    """(cards without text, days needed per group). Database reads only."""
    bundle = insights_repo.insights_bundle(db.session, user_id(), user_tz(), local_today())
    minimum = bundle["min_days"]
    cards = _factor_cards(bundle["factor_gaps"], minimum)
    weekday = _weekday_card(bundle["weekdays"], minimum)
    if weekday:
        cards.append(weekday)
    exam_week = _exam_week_card(bundle.get("before_tests") or {}, minimum)
    if exam_week:
        cards.append(exam_week)
    return cards, minimum


def _five(value: float | None) -> float | None:
    """Mood -2..2 onto the 1-5 check-in scale the pages show."""
    return None if value is None else round(value + 3, 2)


LABELS = {
    "bg": {
        "other": "другите дни",
        "before_test": "преди контролно",
        "weekdays": ("понеделник", "вторник", "сряда", "четвъртък", "петък", "събота", "неделя"),
    },
    "en": {
        "other": "other days",
        "before_test": "before a test",
        "weekdays": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
    },
}


def _number(value, locale: str) -> str:
    text = f"{value:g}" if isinstance(value, float) else str(value)
    return text.replace(".", ",") if locale == "bg" else text


def _labels(data: dict, locale: str) -> tuple[str, str]:
    """Short labels for the two bars, in the page language."""
    words = LABELS.get(locale, LABELS["en"])
    ev = data["evidence"]
    kind = data["kind"]
    if kind == "factor" and ev.get("subject") and ev.get("threshold") is not None:
        try:
            from app.i18n import t as translate

            name = translate(f"emotions.factor.{ev['subject']}", locale=locale)
        except ImportError:
            name = ev["subject"]
        limit = _number(ev["threshold"], locale)
        # the gaps split the days at the median: "low" is up to it, "high" above it
        if ev.get("direction") == "above":
            return f"{name} > {limit}", f"{name} ≤ {limit}"
        return f"{name} ≤ {limit}", f"{name} > {limit}"
    if kind == "weekday" and str(ev.get("subject", "")).isdigit():
        return words["weekdays"][int(ev["subject"]) % 7], words["other"]
    if kind == "exam_week":
        return words["before_test"], words["other"]
    groups = ev["groups"]
    return groups[0].get("label") or "", words["other"]


def _item(card, locale: str | None = None) -> dict[str, Any]:
    data = card.model_dump() if hasattr(card, "model_dump") else dict(card)
    groups = data["evidence"]["groups"]
    with_, without = groups[0], groups[1]
    label_with, label_without = _labels(data, locale or _locale())
    return {
        "kind": data["kind"],
        "subject": data["evidence"].get("subject"),
        "text": data.get("text") or "",
        "text_source": data.get("text_source") or "template",
        "days": data["evidence"]["n"],
        "confidence": data["confidence"],
        "enough_data": data["enough_data"],
        "difference": data["evidence"].get("difference"),
        "evidence": {
            "with": {"count": with_["n"], "avg_mood": _five(with_.get("avg_mood"))},
            "without": {"count": without["n"], "avg_mood": _five(without.get("avg_mood"))},
            "label_with": label_with,
            "label_without": label_without,
        },
    }


def page_insights() -> dict[str, Any]:
    """For pages: stored model wording when it still fits, otherwise the template. Never the model."""
    cards, minimum = build_cards()
    locale = _locale()
    if cards and ai_bridge.has_consent():
        key = ai.insights_hash(cards, locale)
        row = cache_repo.get_ai_cache(db.session, user_id(), "insights", locale)
        if cache_repo.is_fresh(row, key):
            return {"items": row.result.get("items", []), "days_needed": minimum}
    described = ai.describe_insights(cards, locale, use_model=False)
    return {"items": [_item(c) for c in described], "days_needed": minimum}


def api_insights() -> dict[str, Any]:
    """For the API: with consent the model may rephrase (stored per input); without, the template."""
    cards, minimum = build_cards()
    locale = _locale()
    if not cards or not ai_bridge.has_consent():
        described = ai.describe_insights(cards, locale, use_model=False)
        return {"items": [_item(c) for c in described], "days_needed": minimum}

    key = ai.insights_hash(cards, locale)
    row = cache_repo.get_ai_cache(db.session, user_id(), "insights", locale)
    if cache_repo.is_fresh(row, key):
        return {"items": row.result.get("items", []), "days_needed": minimum}

    with ai_bridge.model_call():
        key, described, cacheable = ai.describe_insights_cached(cards, locale, client=ai_bridge.client())
    items = [_item(c) for c in described]
    cache_repo.put_ai_cache(
        db.session, user_id(), "insights", locale, key, {"items": items},
        "model" if cacheable else "fallback",
        None if cacheable else datetime.now(UTC) + FALLBACK_TTL,
    )
    db.session.commit()
    return {"items": items, "days_needed": minimum}
