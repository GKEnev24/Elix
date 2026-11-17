"""The one place where routes reach the AI module.

Builds the inputs the AI functions expect from database rows, checks consent,
and lets tests put in a fake model client (`app.extensions["elix_ai_client"]`).
Entry text is never logged here.
"""

from __future__ import annotations

from typing import Any

from flask import current_app

from app import ai
from app.extensions import db
from app.repositories import emotions as emotions_repo
from app.repositories import journal as journal_repo
from app.repositories import notifications as settings_repo

from .api import api_error, user_id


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


def analyze_text(text: str, locale: str) -> ai.Analysis:
    """Raises ai.AIError when the model gave nothing usable."""
    return ai.analyze_entry(text, locale, custom_emotions(), client=client())


def analyze_and_store(entry) -> Any:
    """Run the analysis on a saved entry. On failure the entry is marked as failed.

    Commits either way and returns the fresh entry.
    """
    try:
        analysis = analyze_text(entry.body, entry.locale)
    except (ai.AIError, ValueError):
        current_app.logger.warning("analysis failed for a journal entry")
        entry = journal_repo.mark_analysis_failed(db.session, user_id(), entry.id)
    else:
        entry = journal_repo.save_analysis(
            db.session, user_id(), entry.id, analysis.model_dump(mode="json")
        )
    db.session.commit()
    return journal_repo.get_entry(db.session, user_id(), entry.id)
