"""Database queries, one module per area.

Every function takes the SQLAlchemy session first and the user id second and
only ever touches that user's rows. Functions flush but never commit: the
caller decides when the transaction ends (`db.session.commit()`).

    from app.extensions import db
    from app.repositories import journal

    entry = journal.create_entry(db.session, current_user.id, body=..., locale="bg")
    db.session.commit()

A missing row, or one that belongs to somebody else, raises NotFound.
"""

from . import (
    account,
    ai_cache,
    chat,
    corrections,
    emotions,
    experiments,
    factors,
    goals,
    insights,
    journal,
    moods,
    notifications,
    safety,
    school,
    stats,
    users,
)
from ._common import NotFound, UnknownEmotion

__all__ = [
    "NotFound",
    "UnknownEmotion",
    "account",
    "ai_cache",
    "chat",
    "corrections",
    "emotions",
    "experiments",
    "factors",
    "goals",
    "insights",
    "journal",
    "moods",
    "notifications",
    "safety",
    "school",
    "stats",
    "users",
]
