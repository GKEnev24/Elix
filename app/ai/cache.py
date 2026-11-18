"""Stable input hashes for the AI results that pages show, so a stored result is
reused until the data behind it changes.

Pages never call the model. They read the stored result for the current hash
(see `summary_hash` and `recommendations_hash`); when it is missing or stale they
show a placeholder and the browser asks an AI route to regenerate it with
`summarize_cached` / `recommend_cached`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from collections.abc import Mapping
from typing import Any, Literal

from pydantic import BaseModel

from .keys import normalize_locale
from .ollama import DEFAULT_MODEL, ChatClient
from .recommendations import recommend
from .schemas import EntryInput, FactorsInput, Recommendations, Summary, to_entries, to_factors
from .summary import summarize

# Bump when a prompt or the shape of a result changes, so old stored results stop matching.
CACHE_VERSION = "1"

Kind = Literal["summary_week", "summary_month", "recommendations", "insights"]


class CachedResult(BaseModel):
    """What to store: the hash it was made for, and the result as JSON."""

    kind: Kind
    locale: str
    input_hash: str
    # False when the model failed and a fixed fallback text was returned instead;
    # do not store it, or store it only briefly, so the next request tries again.
    cacheable: bool
    result: Summary | Recommendations


def _entry_part(entry: EntryInput) -> dict[str, Any]:
    # the entry text itself is not part of the hash: these functions never read it,
    # and the analysis fields change whenever the text is re-analysed
    return {
        "at": entry.occurred_at.isoformat() if entry.occurred_at else None,
        "mood": entry.mood_score,
        "emotions": sorted((e.key, e.intensity) for e in entry.emotions),
        "triggers": sorted(entry.triggers),
        "topics": sorted(t.strip().lower() for t in entry.topics),
        "stress": sorted(s.strip().lower() for s in entry.stress_factors),
        "crisis": entry.crisis,
    }


def _factors_part(day: FactorsInput) -> dict[str, Any]:
    return day.model_dump(mode="json")


def _get(source: Any, name: str) -> Any:
    if source is None:
        return None
    if isinstance(source, Mapping):
        return source.get(name)
    return getattr(source, name, None)


def _plain(value: Any) -> Any:
    if isinstance(value, (list, tuple, set)):
        return sorted(str(v) for v in value)
    return None if value is None else str(value)


def _digest(kind: str, locale: str, payload: dict[str, Any]) -> str:
    body = {
        "v": CACHE_VERSION,
        "model": os.environ.get("OLLAMA_MODEL") or DEFAULT_MODEL,
        "kind": kind,
        "locale": normalize_locale(locale),
        **payload,
    }
    raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _entries_payload(entries: Any) -> list[dict[str, Any]]:
    parts = [_entry_part(e) for e in to_entries(entries)]
    return sorted(parts, key=lambda p: json.dumps(p, sort_keys=True, default=str))


def summary_hash(entries: Any, factors: Any, period: str, locale: str) -> str:
    """Hash of everything `summarize` reads. Same data, same hash, in any order."""
    if period not in ("week", "month"):
        raise ValueError("period must be 'week' or 'month'")
    return _digest(
        f"summary_{period}",
        locale,
        {
            "entries": _entries_payload(entries),
            "factors": sorted(
                (_factors_part(f) for f in to_factors(factors)),
                key=lambda p: json.dumps(p, sort_keys=True),
            ),
        },
    )


def recommendations_hash(
    profile: Any,
    recent_entries: Any,
    factors: Any,
    preferences: Any,
    locale: str,
    day: dt.date | None = None,
) -> str:
    """Hash of everything `recommend` reads, plus the day, so the daily goal changes daily."""
    return _digest(
        "recommendations",
        locale,
        {
            "day": (day or dt.date.today()).isoformat(),
            "age_group": _plain(_get(profile, "age_group")),
            "preferences": {
                name: _plain(_get(preferences, name))
                for name in ("likes", "dislikes", "preferred_types", "goals", "free_time")
            },
            "entries": _entries_payload(recent_entries),
            "factors": sorted(
                (_factors_part(f) for f in to_factors(factors)),
                key=lambda p: json.dumps(p, sort_keys=True),
            ),
        },
    )


def summarize_cached(
    entries: Any,
    factors: Any,
    period: str,
    locale: str,
    client: ChatClient | None = None,
) -> CachedResult:
    """Run `summarize` and return the result with the hash to store it under."""
    key = summary_hash(entries, factors, period, locale)
    result = summarize(entries, factors, period, locale, client=client)
    # an empty period is answered without the model and is just as final
    cacheable = result.source == "model" or result.entry_count == 0
    return CachedResult(
        kind=f"summary_{period}",
        locale=normalize_locale(locale),
        input_hash=key,
        cacheable=cacheable,
        result=result,
    )


def recommend_cached(
    profile: Any,
    recent_entries: Any,
    factors: Any,
    preferences: Any,
    locale: str,
    day: dt.date | None = None,
    client: ChatClient | None = None,
) -> CachedResult:
    """Run `recommend` and return the result with the hash to store it under."""
    key = recommendations_hash(profile, recent_entries, factors, preferences, locale, day)
    result = recommend(profile, recent_entries, factors, preferences, locale, client=client)
    # the crisis answer is fixed, not a model failure
    cacheable = result.source == "model" or result.crisis
    return CachedResult(
        kind="recommendations",
        locale=normalize_locale(locale),
        input_hash=key,
        cacheable=cacheable,
        result=result,
    )


def is_fresh(stored_hash: str | None, current_hash: str) -> bool:
    return stored_hash is not None and stored_hash == current_hash
