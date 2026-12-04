"""The one place where routes reach the AI module.

Builds the inputs the AI functions expect from database rows, checks consent,
and lets tests put in a fake model client (`app.extensions["elix_ai_client"]`).
Entry text is never logged here.
"""

from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Any

from flask import current_app, request
from flask_login import current_user

from app import ai
from app.extensions import db, limiter
from app.repositories import emotions as emotions_repo
from app.repositories import journal as journal_repo
from app.repositories import notifications as settings_repo

from .api import api_error, user_id


# ------------------------------------------------------------------ limits
# The model runs on this computer and one call takes seconds, so AI routes get
# their own limits per user and per address, and only a few calls run at once.


def user_key() -> str:
    if current_user.is_authenticated:
        return f"user:{current_user.id}"
    return f"ip:{request.remote_addr}"


def _ai_limit() -> str:
    return current_app.config.get("AI_RATE_LIMIT", "10 per minute; 120 per day")


def ai_limited(view):
    """Decorator for every route that may call the model."""
    per_user = limiter.limit(_ai_limit, key_func=user_key, scope="ai-user")
    per_address = limiter.limit("60 per minute", scope="ai-address")
    return per_address(per_user(view))


_slots: threading.BoundedSemaphore | None = None
_slots_size = 0
_slots_lock = threading.Lock()


def _semaphore() -> threading.BoundedSemaphore:
    global _slots, _slots_size
    size = max(1, int(current_app.config.get("AI_MAX_CONCURRENT", 2)))
    with _slots_lock:
        if _slots is None or _slots_size != size:
            _slots, _slots_size = threading.BoundedSemaphore(size), size
        return _slots


class AIBusy(Exception):
    """All model slots stayed taken for too long."""


@contextmanager
def ai_slot():
    """Hold one of the AI_MAX_CONCURRENT model slots for the duration of a call."""
    semaphore = _semaphore()
    wait = float(current_app.config.get("AI_QUEUE_WAIT_SECONDS", 20))
    if not semaphore.acquire(timeout=wait):
        raise AIBusy()
    try:
        yield
    finally:
        semaphore.release()


@contextmanager
def model_call():
    """ai_slot() for routes: answers 503 ai_busy when the model is fully booked."""
    try:
        with ai_slot():
            yield
    except AIBusy:
        raise api_error("ai_busy", 503) from None


def client():
    """The model client to use: a fake one in tests, otherwise None (= Ollama)."""
    return current_app.extensions.get("elix_ai_client")


def require_consent() -> None:
    if not settings_repo.has_ai_consent(db.session, user_id()):
        raise api_error("ai_consent_required", 403)


def has_consent() -> bool:
    return settings_repo.has_ai_consent(db.session, user_id())


def custom_emotions() -> list[dict]:
    rows = emotions_repo.list_emotions(db.session, user_id())
    return [
        {"key": e.key, "name": e.label or e.key, "valence": e.valence}
        for e in rows
        if not e.is_builtin
    ]


def entry_input(entry) -> dict[str, Any]:
    """A journal row in the shape of `app.ai.schemas.EntryInput`."""
    return {
        "text": entry.body,
        "occurred_at": entry.occurred_at,
        "emotions": [
            {"key": link.emotion.key, "intensity": link.intensity} for link in entry.shown_emotions
        ],
        "triggers": [t.key for t in entry.triggers],
        "stress_factors": list(entry.stress_factors or []),
        "topics": list(entry.topics or []),
        "mood_score": entry.mood_score,
        "crisis": bool(entry.crisis),
    }


def checkin_input(mood) -> dict[str, Any]:
    """A check-in in the same shape as a journal entry, so summaries and suggestions use it.

    The mood (1..5) becomes the -2..2 score; the note is the text.
    """
    return {
        "text": mood.note or "",
        "occurred_at": mood.occurred_at,
        "emotions": [{"key": link.emotion.key, "intensity": link.intensity} for link in mood.emotions],
        "mood_score": float(mood.mood - 3),
        "crisis": bool(getattr(mood, "crisis", False)),
    }


def recent_inputs(start, end) -> list[dict[str, Any]]:
    """Check-ins (and any older journal entries) between two moments, oldest first."""
    from app.repositories import moods as moods_repo

    items = [entry_input(e) for e in journal_repo.entries_between(db.session, user_id(), start, end)]
    items += [checkin_input(m) for m in moods_repo.list_moods(db.session, user_id(), start=start, end=end, limit=500)]
    return sorted(items, key=lambda i: i["occurred_at"])


def _exam_period_today() -> bool:
    from app.repositories import factors as factors_repo

    from .periods import local_today

    row = factors_repo.get_factors(db.session, user_id(), local_today())
    return bool(row is not None and (row.exam_period or "none") != "none")


def analyze_text(text: str, locale: str) -> ai.Analysis:
    """Raises ai.AIError when the model gave nothing usable.

    The user's own past corrections (at most 3) and today's exam period help the model.
    """
    from app.repositories import corrections as corrections_repo

    hints = corrections_repo.correction_hints(db.session, user_id(), limit=3)
    return ai.analyze_entry(
        text, locale, custom_emotions(), client=client(),
        corrections=hints, exam_period=_exam_period_today(),
    )


def analyze_and_store(entry) -> Any:
    """Run the analysis on a saved entry. On failure the entry is marked as failed.

    Commits either way and returns the fresh entry.
    """
    try:
        with ai_slot():
            analysis = analyze_text(entry.body, entry.locale)
    except (ai.AIError, ValueError, AIBusy):
        current_app.logger.warning("analysis failed for a journal entry")
        entry = journal_repo.mark_analysis_failed(db.session, user_id(), entry.id)
    else:
        entry = journal_repo.save_analysis(
            db.session, user_id(), entry.id, analysis.model_dump(mode="json")
        )
    db.session.commit()
    return journal_repo.get_entry(db.session, user_id(), entry.id)
