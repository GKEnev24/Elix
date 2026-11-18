"""What users change in the AI's emotions, kept as hints for later analyses."""

from __future__ import annotations

from collections.abc import Iterable

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import EmotionCorrection

from ._common import as_uuid
from .journal import get_entry


def _keys(emotions: Iterable) -> list[str]:
    """Accepts keys, (key, intensity) pairs or {"key": ...} dicts."""
    out = []
    for e in emotions:
        if isinstance(e, str):
            key = e
        elif isinstance(e, dict):
            key = e["key"]
        else:
            key = e[0]
        if key not in out:
            out.append(key)
    return out


def add_emotion_correction(
    session: Session,
    user_id,
    entry_id,
    ai_emotions: Iterable,
    user_emotions: Iterable,
    trigger_words: list[str] | None = None,
) -> list[EmotionCorrection]:
    """Record how the user's emotions differ from the AI's for one entry.

    Replaces earlier records for the same entry, so only the latest correction
    counts. One removed and one added emotion become a single "a -> b" record;
    otherwise each removal and each addition is its own record. Returns the
    new records (none when nothing differs).
    """
    entry = get_entry(session, user_id, entry_id)  # NotFound for another user's entry
    session.execute(
        sa.delete(EmotionCorrection)
        .where(EmotionCorrection.journal_entry_id == entry.id)
        .execution_options(synchronize_session=False)
    )
    ai, user = _keys(ai_emotions), _keys(user_emotions)
    removed = [k for k in ai if k not in user]
    added = [k for k in user if k not in ai]
    if len(removed) == 1 and len(added) == 1:
        pairs = [(removed[0], added[0])]
    else:
        pairs = [(k, None) for k in removed] + [(None, k) for k in added]

    rows = [
        EmotionCorrection(
            user_id=entry.user_id, journal_entry_id=entry.id, ai_emotion_key=a,
            user_emotion_key=u, trigger_words=list(trigger_words) if trigger_words else None,
        )
        for a, u in pairs
    ]
    session.add_all(rows)
    session.flush()
    return rows


def top_corrections(session: Session, user_id, limit: int = 5) -> list[dict]:
    """The user's most frequent corrections, as hints for the AI.

    [{"ai_emotion_key", "user_emotion_key", "count", "last_at"}], most frequent first;
    either key may be None (an emotion removed or added).
    """
    rows = session.execute(
        sa.select(
            EmotionCorrection.ai_emotion_key,
            EmotionCorrection.user_emotion_key,
            sa.func.count().label("n"),
            sa.func.max(EmotionCorrection.created_at).label("last_at"),
        )
        .where(EmotionCorrection.user_id == as_uuid(user_id))
        .group_by(EmotionCorrection.ai_emotion_key, EmotionCorrection.user_emotion_key)
        .order_by(sa.desc("n"), sa.desc("last_at"))
        .limit(limit)
    )
    return [
        {"ai_emotion_key": a, "user_emotion_key": u, "count": n, "last_at": last}
        for a, u, n, last in rows
    ]


def correction_hints(session: Session, user_id, limit: int = 3) -> list[dict]:
    """The shape the AI analysis takes as hints: replacements only, built-in emotions only.

    [{"ai_key", "user_key", "count", "word"}], most frequent first. "word" is the
    trigger word noted most often with that replacement (cut to 30 characters), or None.
    """
    from collections import Counter

    from app.models.catalog import EMOTIONS

    rows = session.execute(
        sa.select(EmotionCorrection.ai_emotion_key, EmotionCorrection.user_emotion_key,
                  EmotionCorrection.trigger_words, EmotionCorrection.created_at)
        .where(EmotionCorrection.user_id == as_uuid(user_id),
               EmotionCorrection.ai_emotion_key.is_not(None),
               EmotionCorrection.user_emotion_key.is_not(None))
    )
    pairs: dict[tuple[str, str], dict] = {}
    for ai, user, words, created in rows:
        if ai == user or ai not in EMOTIONS or user not in EMOTIONS:
            continue
        item = pairs.setdefault((ai, user), {"count": 0, "words": Counter(), "last": created})
        item["count"] += 1
        item["words"].update(w.strip()[:30] for w in (words or []) if w and w.strip())
        item["last"] = max(item["last"], created)
    ranked = sorted(pairs.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
    return [
        {"ai_key": ai, "user_key": user, "count": item["count"],
         "word": item["words"].most_common(1)[0][0] if item["words"] else None}
        for (ai, user), item in ranked[:limit]
    ]
