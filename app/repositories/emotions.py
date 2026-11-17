"""Emotion catalogue: the built-in rows and each user's own emotions."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import Emotion
from app.models.catalog import EMOTION_COLORS, EMOTIONS

from ._common import NotFound, UnknownEmotion, as_uuid


def ensure_builtin_emotions(session: Session) -> int:
    """Insert the built-in emotions that are missing. Returns how many were added."""
    existing = set(
        session.scalars(sa.select(Emotion.key).where(Emotion.is_builtin.is_(True)))
    )
    added = 0
    for key, valence in EMOTIONS.items():
        if key in existing:
            continue
        session.add(
            Emotion(key=key, valence=valence, is_builtin=True, color=EMOTION_COLORS[key])
        )
        added += 1
    session.flush()
    return added


def _visible(user_id: uuid.UUID):
    return sa.or_(Emotion.is_builtin.is_(True), Emotion.owner_user_id == user_id)


def list_emotions(session: Session, user_id) -> list[Emotion]:
    """Built-ins first (catalogue order), then the user's own by name."""
    user_id = as_uuid(user_id)
    rows = list(session.scalars(sa.select(Emotion).where(_visible(user_id))))
    order = {key: i for i, key in enumerate(EMOTIONS)}
    rows.sort(key=lambda e: (not e.is_builtin, order.get(e.key, 0), e.label or ""))
    return rows


def emotions_by_key(session: Session, user_id, keys: Iterable[str]) -> dict[str, Emotion]:
    """Look up emotions the user may use. Raises UnknownEmotion for anything else."""
    user_id = as_uuid(user_id)
    wanted = set(keys)
    if not wanted:
        return {}
    rows = session.scalars(
        sa.select(Emotion).where(Emotion.key.in_(wanted), _visible(user_id))
    )
    found = {e.key: e for e in rows}
    missing = wanted - set(found)
    if missing:
        raise UnknownEmotion(", ".join(sorted(missing)))
    return found


def custom_valences(session: Session, user_id) -> dict[str, int]:
    """key -> valence of the user's own emotions, for mood_score()."""
    rows = session.execute(
        sa.select(Emotion.key, Emotion.valence).where(
            Emotion.owner_user_id == as_uuid(user_id)
        )
    )
    return {key: valence for key, valence in rows}


def create_custom_emotion(
    session: Session, user_id, *, label: str, valence: int, color: str | None = None
) -> Emotion:
    emotion = Emotion.custom(as_uuid(user_id), label.strip(), valence, color)
    session.add(emotion)
    session.flush()
    return emotion


def delete_custom_emotion(session: Session, user_id, emotion_id) -> None:
    """Built-ins can't be deleted. Entries lose this emotion but stay."""
    emotion = session.scalar(
        sa.select(Emotion).where(
            Emotion.id == as_uuid(emotion_id), Emotion.owner_user_id == as_uuid(user_id)
        )
    )
    if emotion is None:
        raise NotFound("emotion")
    session.delete(emotion)
    session.flush()
