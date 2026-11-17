"""Reminder settings and in-app notifications."""

from flask import Blueprint
from flask_login import current_user, login_required

from app.extensions import db
from app.repositories import NotFound
from app.repositories import notifications as notifications_repo
from app.schemas.common import OkOut
from app.schemas.notifications import (
    DueOut,
    NotificationListOut,
    NotificationOut,
    NotificationSettingsIn,
    NotificationSettingsOut,
)
from app.services import reminders
from app.services.api import api_error, body, send, user_id

bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")

SETTING_FIELDS = (
    "enabled",
    "checkin_enabled",
    "checkin_time",
    "journal_enabled",
    "journal_time",
    "weekly_summary_enabled",
    "goal_reminders_enabled",
)


def _settings_out(row) -> NotificationSettingsOut:
    return NotificationSettingsOut(**{field: getattr(row, field) for field in SETTING_FIELDS})


def _out(row) -> NotificationOut:
    return NotificationOut(id=row.id, type=row.type, text=row.text, created_at=row.created_at, read_at=row.read_at)


@bp.get("/settings")
@login_required
def get_settings():
    row = notifications_repo.get_notification_settings(db.session, user_id())
    db.session.commit()
    return send(_settings_out(row))


@bp.patch("/settings")
@login_required
def update_settings():
    data = body(NotificationSettingsIn)
    row = notifications_repo.get_notification_settings(db.session, user_id())
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(row, field, value)
    db.session.commit()
    return send(_settings_out(row))


@bp.get("")
@login_required
def list_notifications():
    rows = notifications_repo.list_notifications(db.session, user_id())
    unread = notifications_repo.unread_count(db.session, user_id())
    return send(NotificationListOut(items=[_out(r) for r in rows], unread=unread))


@bp.get("/due")
@login_required
def due():
    """Reminders that became due since the last call; the browser shows them."""
    rows = reminders.due_for_user(db.session, current_user._get_current_object())
    db.session.commit()
    return send(DueOut(items=[_out(r) for r in rows]))


@bp.post("/<notification_id>/read")
@login_required
def mark_read(notification_id: str):
    try:
        row = notifications_repo.mark_read(db.session, user_id(), notification_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None
    db.session.commit()
    return send(_out(row))


@bp.post("/read-all")
@login_required
def mark_all_read():
    notifications_repo.mark_all_read(db.session, user_id())
    db.session.commit()
    return send(OkOut())
