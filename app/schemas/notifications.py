"""/api/notifications."""

from __future__ import annotations

from datetime import time
from typing import Literal
from uuid import UUID

from .common import Schema, UtcDateTime

NotificationType = Literal["checkin", "journal", "weekly_summary", "goal", "experiment"]


class NotificationSettingsOut(Schema):
    enabled: bool  # master switch
    checkin_enabled: bool
    checkin_time: time  # local time of the user, "HH:MM"
    journal_enabled: bool
    journal_time: time
    weekly_summary_enabled: bool
    goal_reminders_enabled: bool


class NotificationSettingsIn(Schema):
    """PATCH /api/notifications/settings, send only what changes."""

    enabled: bool | None = None
    checkin_enabled: bool | None = None
    checkin_time: time | None = None
    journal_enabled: bool | None = None
    journal_time: time | None = None
    weekly_summary_enabled: bool | None = None
    goal_reminders_enabled: bool | None = None


class NotificationOut(Schema):
    id: UUID
    type: NotificationType
    text: str
    created_at: UtcDateTime
    read_at: UtcDateTime | None = None


class NotificationListOut(Schema):
    items: list[NotificationOut]
    unread: int


class DueOut(Schema):
    """GET /api/notifications/due: what the browser should show right now."""

    items: list[NotificationOut]
