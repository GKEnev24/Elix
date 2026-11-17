"""Stored AI results (summaries, recommendations) so pages only read, never wait."""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import AiCache

from ._common import as_utc, as_uuid


def get_ai_cache(session: Session, user_id, kind: str, locale: str) -> AiCache | None:
    """The stored result or None. It may be stale: compare input_hash and check
    is_fresh() before trusting it."""
    return session.scalar(
        sa.select(AiCache).where(
            AiCache.user_id == as_uuid(user_id), AiCache.kind == kind, AiCache.locale == locale
        )
    )


def is_fresh(row: AiCache | None, input_hash: str, now: datetime | None = None) -> bool:
    """True when the row was made from this exact input and has not expired."""
    if row is None or row.input_hash != input_hash:
        return False
    if row.expires_at is None:
        return True
    return as_utc(row.expires_at) > (now or datetime.now(UTC))


def put_ai_cache(
    session: Session,
    user_id,
    kind: str,
    locale: str,
    input_hash: str,
    result: dict,
    source: str,
    expires_at: datetime | None = None,
) -> AiCache:
    """Store a result, replacing the previous one of the same kind and locale."""
    row = get_ai_cache(session, user_id, kind, locale)
    if row is None:
        row = AiCache(user_id=as_uuid(user_id), kind=kind, locale=locale)
        session.add(row)
    row.input_hash = input_hash
    row.result = result
    row.source = source
    row.expires_at = expires_at
    row.updated_at = datetime.now(UTC)
    session.flush()
    return row


def delete_ai_cache(session: Session, user_id, kind: str | None = None) -> int:
    """Forget the user's stored results (all kinds, or one). Returns how many.

    Called when AI consent is withdrawn and when the user's data is wiped.
    """
    statement = sa.delete(AiCache).where(AiCache.user_id == as_uuid(user_id))
    if kind is not None:
        statement = statement.where(AiCache.kind == kind)
    result = session.execute(statement.execution_options(synchronize_session=False))
    session.expire_all()
    return result.rowcount
