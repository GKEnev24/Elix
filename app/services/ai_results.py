"""Stored AI results (weekly/monthly summary, recommendations).

Pages read the last stored result and a `needs_refresh` flag; they never call
the model. The API routes run the model (through app.ai's *_cached helpers)
and store the answer, keyed by a hash of exactly the data it was made from.
A result made from a fallback text (model down or busy) is kept only briefly.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from flask_login import current_user

from app import ai
from app.extensions import db
from app.repositories import ai_cache as cache_repo
from app.repositories import factors as factors_repo
from app.repositories import goals as goals_repo
from app.repositories import journal as journal_repo

from . import ai_bridge
from .api import user_id
from .periods import local_today, period_range

FALLBACK_TTL = timedelta(minutes=10)
RECENT_DAYS = 14


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


def _expiry(cacheable: bool) -> datetime | None:
    return None if cacheable else datetime.now(UTC) + FALLBACK_TTL


# ------------------------------------------------------------------ summary


def summary_inputs(period: str) -> dict[str, Any]:
    first, last, start, end = period_range(period)
    entries = journal_repo.entries_between(db.session, user_id(), start, end)
    return {
        "first": first,
        "last": last,
        "entries": [ai_bridge.entry_input(e) for e in entries],
        "factors": factors_repo.factors_range(db.session, user_id(), first, last),
    }


def stored_summary(period: str) -> dict[str, Any]:
    """For a page: the last stored summary of this period, and whether it is out of date."""
    data = summary_inputs(period)
    locale = _locale()
    key = ai.summary_hash(data["entries"], data["factors"], period, locale)
    row = cache_repo.get_ai_cache(db.session, user_id(), f"summary_{period}", locale)
    return {
        "period": period,
        "date_from": data["first"].isoformat(),
        "date_to": data["last"].isoformat(),
        "entry_count": len(data["entries"]),
        "text": (row.result or {}).get("text") if row else None,
        "generated_at": row.updated_at.isoformat() if row and row.updated_at else None,
        "needs_refresh": bool(data["entries"]) and not cache_repo.is_fresh(row, key),
    }


def fresh_summary(period: str) -> dict[str, Any]:
    """For the API: the stored summary if it still fits the data, otherwise a new one."""
    data = summary_inputs(period)
    locale = _locale()
    kind = f"summary_{period}"
    key = ai.summary_hash(data["entries"], data["factors"], period, locale)
    row = cache_repo.get_ai_cache(db.session, user_id(), kind, locale)
    if cache_repo.is_fresh(row, key):
        result = row.result
        generated = row.updated_at
    else:
        with ai_bridge.model_call():
            cached = ai.summarize_cached(
                data["entries"], data["factors"], period, locale, client=ai_bridge.client()
            )
        result = cached.result.model_dump(mode="json")
        cache_repo.put_ai_cache(
            db.session, user_id(), kind, locale, cached.input_hash, result,
            cached.result.source, _expiry(cached.cacheable),
        )
        db.session.commit()
        generated = datetime.now(UTC)
    return {"first": data["first"], "last": data["last"], "result": result, "generated_at": generated}


# ---------------------------------------------------------- recommendations


def _recommend_inputs() -> dict[str, Any]:
    end = datetime.now(UTC)
    entries = journal_repo.entries_between(db.session, user_id(), end - timedelta(days=RECENT_DAYS), end)
    today = local_today()
    return {
        "profile": {"display_name": current_user.display_name, "age_group": current_user.age_group},
        "entries": [ai_bridge.entry_input(e) for e in entries],
        "factors": factors_repo.factors_range(db.session, user_id(), today - timedelta(days=RECENT_DAYS), today),
        "preferences": {
            "active_goals": [g.text for g in goals_repo.list_goals(db.session, user_id(), status="active")]
        },
        "day": today,
    }


def recommendations_need_refresh() -> bool:
    """For a page: are the saved suggestions older than the data they should be about?"""
    data = _recommend_inputs()
    locale = _locale()
    key = ai.recommendations_hash(
        data["profile"], data["entries"], data["factors"], data["preferences"], locale, data["day"]
    )
    row = cache_repo.get_ai_cache(db.session, user_id(), "recommendations", locale)
    return not cache_repo.is_fresh(row, key)


def fresh_recommendations(force: bool = False):
    """For the API: (saved Recommendation rows, crisis). Runs the model only when the data changed."""
    data = _recommend_inputs()
    locale = _locale()
    key = ai.recommendations_hash(
        data["profile"], data["entries"], data["factors"], data["preferences"], locale, data["day"]
    )
    row = cache_repo.get_ai_cache(db.session, user_id(), "recommendations", locale)
    saved = goals_repo.list_recommendations(db.session, user_id(), limit=6)
    if not force and saved and cache_repo.is_fresh(row, key):
        return saved, bool((row.result or {}).get("crisis"))

    with ai_bridge.model_call():
        cached = ai.recommend_cached(
            data["profile"], data["entries"], data["factors"], data["preferences"], locale,
            day=data["day"], client=ai_bridge.client(),
        )
    result = cached.result
    cache_repo.put_ai_cache(
        db.session, user_id(), "recommendations", locale, cached.input_hash,
        result.model_dump(mode="json"), result.source, _expiry(cached.cacheable),
    )
    rows = []
    if not result.crisis:
        rows = goals_repo.add_recommendations(db.session, user_id(), [(i.type, i.text) for i in result.items])
    db.session.commit()
    return rows, result.crisis
