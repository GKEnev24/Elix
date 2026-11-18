"""Accounts and password reset tokens."""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import PasswordResetToken, User

from ._common import as_uuid


def get_by_email(session: Session, email: str) -> User | None:
    """Emails are stored lower-cased; the lookup ignores case and spaces."""
    return session.scalar(sa.select(User).where(User.email == email.strip().lower()))


def set_pin_hash(session: Session, user_id, pin_hash: str | None) -> User:
    """Set or clear (None) the app-lock PIN. Only a hash is ever stored."""
    from ._common import NotFound

    user = session.get(User, as_uuid(user_id))
    if user is None:
        raise NotFound("user")
    user.pin_hash = pin_hash
    session.flush()
    return user


def add_reset_token(
    session: Session, user_id, token_hash: str, expires_at: datetime
) -> PasswordResetToken:
    """Store the hash of a new reset token (never the token itself)."""
    token = PasswordResetToken(
        user_id=as_uuid(user_id), token_hash=token_hash, expires_at=expires_at
    )
    session.add(token)
    session.flush()
    return token


def find_reset_token(session: Session, token_hash: str) -> PasswordResetToken | None:
    """A token that is unused and not expired, or None."""
    return session.scalar(
        sa.select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > datetime.now(UTC),
        )
    )


def use_reset_tokens(session: Session, user_id) -> int:
    """Mark every unused token of the user as used. Returns how many."""
    result = session.execute(
        sa.update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == as_uuid(user_id),
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=datetime.now(UTC))
        .execution_options(synchronize_session=False)
    )
    session.expire_all()
    return result.rowcount
