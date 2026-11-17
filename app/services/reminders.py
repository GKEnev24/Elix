"""Reminders: which in-app notifications are due for a user right now.

Used by GET /api/notifications/due (the open browser asks every few minutes)
and by the optional APScheduler job, which does the same for every user.
A reminder of one type is created at most once per day (weekly summary: once
per week). Nothing here reads entry text.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import sqlalchemy as sa
from flask import Flask
from sqlalchemy.orm import Session

from app.models import JournalEntry, MoodEntry, Notification, NotificationSettings, User
from app.repositories import goals as goals_repo
from app.repositories import notifications as notifications_repo
from app.repositories._common import day_start, zone

TEXTS = {
    "checkin": {
        "bg": "Как се чувстваш днес? Отбележи настроението си за минута.",
        "en": "How are you feeling today? Take a minute to log your mood.",
    },
    "journal": {
        "bg": "Имаш ли няколко реда за деня си? Дневникът те чака.",
        "en": "Got a few lines about your day? Your journal is waiting.",
    },
    "weekly_summary": {
        "bg": "Седмицата приключи. Виж как мина в картата на настроението.",
        "en": "The week is over. See how it went on your Mood Map.",
    },
    "goal": {
        "bg": "Имаш цели за днес: {goals}",
        "en": "You have goals for today: {goals}",
    },
}

WEEKLY_SUMMARY_DAY = 6  # Sunday
WEEKLY_SUMMARY_HOUR = 18
GOAL_REMINDER_HOUR = 9


def _text(kind: str, locale: str, **values) -> str:
    texts = TEXTS[kind]
    return (texts.get(locale) or texts["en"]).format(**values)[:500]


def _has_record(session: Session, model, user_id, since: datetime) -> bool:
    return (
        session.scalar(
            sa.select(model.id).where(model.user_id == user_id, model.occurred_at >= since).limit(1)
        )
        is not None
    )


def due_for_user(session: Session, user: User, now: datetime | None = None) -> list[Notification]:
    """Create the reminders that are due now and return them. Flushes, does not commit."""
    settings = notifications_repo.get_notification_settings(session, user.id)
    if not settings.enabled:
        return []

    now = now or datetime.now(UTC)
    local_now = now.astimezone(zone(user.timezone))
    today = local_now.date()
    today_start = day_start(today, user.timezone)
    created: list[Notification] = []

    def add(kind: str, text: str, since: datetime) -> None:
        if not notifications_repo.notified_since(session, user.id, kind, since):
            created.append(notifications_repo.create_notification(session, user.id, type=kind, text=text))

    if settings.checkin_enabled and local_now.time() >= settings.checkin_time:
        if not _has_record(session, MoodEntry, user.id, today_start):
            add("checkin", _text("checkin", user.language), today_start)

    if settings.journal_enabled and local_now.time() >= settings.journal_time:
        if not _has_record(session, JournalEntry, user.id, today_start):
            add("journal", _text("journal", user.language), today_start)

    if (
        settings.weekly_summary_enabled
        and local_now.weekday() == WEEKLY_SUMMARY_DAY
        and local_now.hour >= WEEKLY_SUMMARY_HOUR
    ):
        add("weekly_summary", _text("weekly_summary", user.language), today_start - timedelta(days=6))

    if settings.goal_reminders_enabled and local_now.hour >= GOAL_REMINDER_HOUR:
        goals = goals_repo.goals_due(session, user.id, today)
        if goals:
            names = ", ".join(g.text for g in goals[:3])
            add("goal", _text("goal", user.language, goals=names), today_start)

    return created


def run_for_all_users(app: Flask) -> int:
    """The scheduler job: reminders for every active user with notifications on."""
    from app.extensions import db

    with app.app_context():
        users = db.session.scalars(
            sa.select(User)
            .outerjoin(NotificationSettings, NotificationSettings.user_id == User.id)
            .where(
                User.is_active.is_(True),
                sa.or_(NotificationSettings.enabled.is_(True), NotificationSettings.user_id.is_(None)),
            )
        ).all()
        total = 0
        for user in users:
            try:
                total += len(due_for_user(db.session, user))
                db.session.commit()
            except Exception:
                db.session.rollback()
                app.logger.exception("reminders failed for one user")
        return total


def start_scheduler(app: Flask, minutes: int = 5):
    """Start the background job when SCHEDULER_ENABLED is set. Returns the scheduler or None."""
    if not app.config.get("SCHEDULER_ENABLED") or app.config.get("TESTING"):
        return None
    from apscheduler.schedulers.background import BackgroundScheduler

    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(
        run_for_all_users, "interval", minutes=minutes, args=[app],
        id="elix-reminders", replace_existing=True, max_instances=1, coalesce=True,
    )
    scheduler.start()
    app.extensions["elix_scheduler"] = scheduler
    return scheduler
