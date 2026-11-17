"""In-app notifications and the per-user settings rows."""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import Notification, NotificationSettings, PrivacySettings, User

from ._common import NotFound, as_uuid

# ------------------------------------------------------------------ settings


def get_privacy(session: Session, user_id) -> PrivacySettings:
    """The user's privacy row, created with the defaults (no AI consent) when missing."""
    user_id = as_uuid(user_id)
    row = session.get(PrivacySettings, user_id)
    if row is None:
        row = PrivacySettings(user_id=user_id)
        session.add(row)
        session.flush()
    return row


def set_ai_consent(session: Session, user_id, consent: bool) -> PrivacySettings:
    """Withdrawing consent also forgets the stored AI summaries and recommendations."""
    from .ai_cache import delete_ai_cache

    row = get_privacy(session, user_id)
    if row.ai_consent != consent:
        row.ai_consent = consent
        row.consent_at = datetime.now(UTC) if consent else None
        session.flush()
    if not consent:
        delete_ai_cache(session, user_id)
        row = get_privacy(session, user_id)
    return row


def has_ai_consent(session: Session, user_id) -> bool:
    return bool(
        session.scalar(
            sa.select(PrivacySettings.ai_consent).where(
                PrivacySettings.user_id == as_uuid(user_id)
            )
        )
    )


def get_notification_settings(session: Session, user_id) -> NotificationSettings:
    user_id = as_uuid(user_id)
    row = session.get(NotificationSettings, user_id)
    if row is None:
        row = NotificationSettings(user_id=user_id)
        session.add(row)
        session.flush()
    return row


def users_for_reminders(session: Session) -> list[tuple[User, NotificationSettings | None]]:
    """Active users whose notifications are on, with their settings row.

    The settings are None for a user who never opened the settings page; the
    defaults (notifications on) apply then. For the background reminder job,
    so it is deliberately not limited to one user.
    """
    rows = session.execute(
        sa.select(User, NotificationSettings)
        .outerjoin(NotificationSettings, NotificationSettings.user_id == User.id)
        .where(
            User.is_active.is_(True),
            sa.or_(NotificationSettings.user_id.is_(None), NotificationSettings.enabled.is_(True)),
        )
        .order_by(User.created_at)
    )
    return [(user, settings) for user, settings in rows]


# ------------------------------------------------------------- notifications


def create_notification(session: Session, user_id, *, type: str, text: str) -> Notification:
    row = Notification(user_id=as_uuid(user_id), type=type, text=text)
    session.add(row)
    session.flush()
    return row


def list_notifications(
    session: Session, user_id, *, unread_only: bool = False, limit: int = 50
) -> list[Notification]:
    query = sa.select(Notification).where(Notification.user_id == as_uuid(user_id))
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    return list(session.scalars(query.order_by(Notification.created_at.desc()).limit(limit)))


def unread_count(session: Session, user_id) -> int:
    return session.scalar(
        sa.select(sa.func.count())
        .select_from(Notification)
        .where(Notification.user_id == as_uuid(user_id), Notification.read_at.is_(None))
    )


def mark_read(session: Session, user_id, notification_id) -> Notification:
    row = session.scalar(
        sa.select(Notification).where(
            Notification.id == as_uuid(notification_id),
            Notification.user_id == as_uuid(user_id),
        )
    )
    if row is None:
        raise NotFound("notification")
    if row.read_at is None:
        row.read_at = datetime.now(UTC)
        session.flush()
    return row


def mark_all_read(session: Session, user_id) -> int:
    result = session.execute(
        sa.update(Notification)
        .where(Notification.user_id == as_uuid(user_id), Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    return result.rowcount


def notified_since(session: Session, user_id, type: str, since: datetime) -> bool:
    """Was a notification of this type already created since then? Avoids duplicates."""
    return (
        session.scalar(
            sa.select(Notification.id)
            .where(
                Notification.user_id == as_uuid(user_id),
                Notification.type == type,
                Notification.created_at >= since,
            )
            .limit(1)
        )
        is not None
    )
