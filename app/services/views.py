"""Read-only data builders shared by the JSON API and the server-rendered pages.

Each function returns the response model the API sends, so a page and its API
call can never show different data. None of them calls the AI model.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from flask_login import current_user

from app.extensions import db
from app.repositories import NotFound
from app.repositories import chat as chat_repo
from app.repositories import emotions as emotions_repo
from app.repositories import factors as factors_repo
from app.repositories import goals as goals_repo
from app.repositories import school as school_repo
from app.repositories import journal as journal_repo
from app.repositories import moods as moods_repo
from app.repositories import notifications as notifications_repo
from app.repositories import stats as stats_repo
from app.repositories._common import range_bounds, zone
from app.schemas.activities import FactorsOut
from app.schemas.ai import (
    ConversationListOut,
    ConversationOut,
    GoalListOut,
    GoalOut,
    RecommendationOut,
    RecommendationsOut,
)
from app.schemas.auth import AiModeOut, AppLockOut, PrivacyOut, PrivacySummaryOut, UserOut
from app.schemas.journal import JournalListOut, JournalListQuery, JournalOut
from app.schemas.moods import CalendarDay, EmotionListOut, MoodCalendarOut, MoodListOut, MoodListQuery
from app.schemas.school import NextExamOut, SchoolEventListOut, SchoolEventOut
from app.schemas.notifications import NotificationListOut, NotificationOut, NotificationSettingsOut
from app.schemas.stats import (
    CompareWeeksOut,
    CorrelationsOut,
    DashboardOut,
    DistributionOut,
    EmotionCount,
    MoodMapOut,
    StatsOverviewOut,
    TodayCheckin,
    TrendOut,
    TriggerMood,
    WeekdayMood,
    WeekSummary,
)

from . import insights
from .api import api_error, user_id
from .periods import day_range, local_today, period_range, previous_range, user_tz
from .serialize import emotion_out, emotion_scores, journal_item, journal_out, mood_out

MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
NOTIFICATION_SETTING_FIELDS = (
    "enabled",
    "checkin_enabled",
    "checkin_time",
    "journal_enabled",
    "journal_time",
    "weekly_summary_enabled",
    "goal_reminders_enabled",
)


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


# ------------------------------------------------------------------ account


def profile() -> UserOut:
    from .accounts import user_out

    return user_out(current_user._get_current_object())


def privacy() -> PrivacyOut:
    row = notifications_repo.get_privacy(db.session, user_id())
    return PrivacyOut(
        ai_consent=row.ai_consent,
        consent_at=row.consent_at,
        profile_visibility=row.profile_visibility,
        analytics_opt_in=row.analytics_opt_in,
    )


def notification_settings() -> NotificationSettingsOut:
    row = notifications_repo.get_notification_settings(db.session, user_id())
    return NotificationSettingsOut(**{f: getattr(row, f) for f in NOTIFICATION_SETTING_FIELDS})


def notification_out(row) -> NotificationOut:
    return NotificationOut(id=row.id, type=row.type, text=row.text, created_at=row.created_at, read_at=row.read_at)


def notifications() -> NotificationListOut:
    rows = notifications_repo.list_notifications(db.session, user_id())
    unread = notifications_repo.unread_count(db.session, user_id())
    return NotificationListOut(items=[notification_out(r) for r in rows], unread=unread)


# -------------------------------------------------------------------- moods


def moods(q: MoodListQuery) -> MoodListOut:
    try:
        offset = int(q.cursor) if q.cursor else 0
    except ValueError:
        raise api_error("invalid_input", 400, {"cursor": "invalid cursor"}) from None
    start, end = day_range(q.date_from, q.date_to)
    rows = moods_repo.list_moods(
        db.session, user_id(), start=start, end=end, emotion=q.emotion, limit=q.limit + 1, offset=offset
    )
    valences = emotions_repo.custom_valences(db.session, user_id())
    page = rows[: q.limit]
    next_cursor = str(offset + q.limit) if len(rows) > q.limit else None
    return MoodListOut(items=[mood_out(r, valences) for r in page], next_cursor=next_cursor)


def mood_calendar(month: str | None = None) -> MoodCalendarOut:
    month = month or local_today().strftime("%Y-%m")
    match = MONTH.match(month)
    if not match:
        raise api_error("invalid_input", 400, {"month": "use YYYY-MM"})
    days = moods_repo.calendar_month(db.session, user_id(), int(match.group(1)), int(match.group(2)), user_tz())
    return MoodCalendarOut(
        month=month,
        days=[
            CalendarDay(
                date=d["date"], count=d["count"], avg_mood=d["avg_mood"],
                top_emotion=d["emotions"][0] if d["emotions"] else None,
                emotions=d["emotions"],
            )
            for d in days
        ],
    )


def emotions() -> EmotionListOut:
    return EmotionListOut(items=[emotion_out(e) for e in emotions_repo.list_emotions(db.session, user_id())])


# ------------------------------------------------------------------ journal


def journal_list(q: JournalListQuery) -> JournalListOut:
    start, end = day_range(q.date_from, q.date_to)
    try:
        rows, next_cursor = journal_repo.list_entries(
            db.session, user_id(), q=q.q, start=start, end=end,
            emotion=q.emotion, activity=q.activity, cursor=q.cursor, limit=q.limit,
        )
    except (NotFound, ValueError):
        raise api_error("invalid_input", 400, {"cursor": "invalid cursor"}) from None
    return JournalListOut(items=[journal_item(e) for e in rows], next_cursor=next_cursor)


def journal_row(entry_id: str):
    try:
        return journal_repo.get_entry(db.session, user_id(), entry_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None


def journal_entry(entry_id: str) -> JournalOut:
    return journal_out(journal_row(entry_id))


# -------------------------------------------------------------------- stats


def _bundle(start, end) -> dict:
    """Every statistic of one period from a single load (three queries)."""
    return stats_repo.period_bundle(db.session, user_id(), start, end, user_tz())


def stats_overview(period: str) -> StatsOverviewOut:
    first, last, start, end = period_range(period)
    data = _bundle(start, end)
    return StatsOverviewOut(
        period=period, date_from=first, date_to=last,
        entry_count=data["counts"]["journal"], checkin_count=data["counts"]["moods"],
        avg_mood=data["summary"]["avg_mood"],
        top_emotions=[EmotionCount(**e) for e in data["emotion_frequency"][:5]],
        top_triggers=[TriggerMood(**t) for t in data["trigger_mood"][:5]],
        by_weekday=[WeekdayMood(**w) for w in data["weekday_averages"]],
        streak_days=insights.streak_days(),
    )


def stats_distribution(period: str) -> DistributionOut:
    _, _, start, end = period_range(period)
    return DistributionOut(
        period=period,
        moods=stats_repo.distribution(db.session, user_id(), start, end),
        emotions=insights.emotion_counts(start, end),
    )


def stats_trend(period: str, bucket: str = "day") -> TrendOut:
    # a single day has no trend, so "day" shows the last week day by day
    first, last, _, _ = period_range("week" if period == "day" else period)
    points = insights.weekly_trend(first, last) if bucket == "week" else insights.daily_trend(first, last)
    return TrendOut(period=period, bucket=bucket, points=points)


def _week(summary: dict) -> WeekSummary:
    return WeekSummary(
        week_start=summary["week_start"], entry_count=summary["count"], avg_mood=summary["avg_mood"],
        top_emotions=[EmotionCount(**e) for e in summary["top_emotions"]],
    )


def stats_compare_weeks() -> CompareWeeksOut:
    result = stats_repo.compare_weeks(db.session, user_id(), user_tz(), local_today())
    return CompareWeeksOut(
        current=_week(result["this_week"]), previous=_week(result["last_week"]), mood_delta=result["mood_change"]
    )


def stats_correlations(period: str) -> CorrelationsOut:
    first, last, _, _ = period_range("month" if period == "day" else period)
    return CorrelationsOut(period=period, items=insights.correlations(first, last))


# ---------------------------------------------------------------- dashboard


def _greeting(now: datetime) -> str:
    if now.hour < 12:
        return "morning"
    return "afternoon" if now.hour < 18 else "evening"


def dashboard() -> DashboardOut:
    from .motivation import message_for

    today = local_today()
    tz = user_tz()
    day_start, day_end = range_bounds(today, today, tz)
    _, _, week_start, week_end = period_range("week")
    _, _, month_start, month_end = period_range("month")

    todays = moods_repo.list_moods(db.session, user_id(), start=day_start, end=day_end, limit=1)
    recent, _ = journal_repo.list_entries(db.session, user_id(), limit=3)
    latest_mood = moods_repo.list_moods(db.session, user_id(), limit=1)
    # the newest of: the latest check-in, the latest analysed journal entry
    candidates = []
    if latest_mood:
        candidates.append((latest_mood[0].occurred_at, emotion_scores(latest_mood[0].emotions)))
    for entry in recent:
        if entry.shown_emotions:
            candidates.append((entry.occurred_at, emotion_scores(entry.shown_emotions)))
            break
    current = max(candidates, key=lambda c: c[0].replace(tzinfo=None))[1] if candidates else []

    privacy_row = notifications_repo.get_privacy(db.session, user_id())
    return DashboardOut(
        display_name=current_user.display_name,
        greeting=_greeting(datetime.now(zone(tz))),
        today=TodayCheckin(done=bool(todays), entry=mood_out(todays[0]) if todays else None),
        current_mood=current,
        recent_entries=[journal_item(e) for e in recent],
        week=insights.period_summary(week_start, week_end),
        month=insights.period_summary(month_start, month_end),
        trend=insights.daily_trend(today - timedelta(days=13), today),
        motivation=message_for(today, _locale()),
        ai_consent=privacy_row.ai_consent,
        unread_notifications=notifications_repo.unread_count(db.session, user_id()),
        streak_days=insights.streak_days(),
    )


# ----------------------------------------------------------------- mood map


def mood_map(period: str) -> MoodMapOut:
    first, last, start, end = period_range(period)
    prev_start, prev_end = previous_range(period)
    data = _bundle(start, end)
    slices = insights.wheel(start, end, data["emotion_frequency"])
    return MoodMapOut(
        period=period, date_from=first, date_to=last,
        entry_count=sum(s.count for s in slices),
        wheel=slices,
        changes=insights.emotion_changes(slices, prev_start, prev_end),
        trend=insights.daily_trend(first, last, data["daily_mood"]),
        triggers=[TriggerMood(**t) for t in data["trigger_mood"]],
        by_weekday=[WeekdayMood(**w) for w in data["weekday_averages"]],
        activity_links=insights.activity_links(first, last),
    )


# --------------------------------------------------------------- activities


def factors_out(day: date, row) -> FactorsOut:
    if row is None:
        return FactorsOut(date=day, exists=False)
    return FactorsOut(
        date=day, exists=True, **factors_repo.factors_dict(row), exam_period=row.exam_period or "none"
    )


def factors_day(day: date) -> FactorsOut:
    row = factors_repo.get_factors(db.session, user_id(), day)
    if row is None:
        return FactorsOut(date=day, exists=False)
    return factors_out(day, row)


def goal_out(row) -> GoalOut:
    return GoalOut(
        id=row.id, text=row.text, type=row.type, due_date=row.due_date, status=row.status, created_at=row.created_at
    )


def goals(status: str | None = None) -> GoalListOut:
    return GoalListOut(items=[goal_out(g) for g in goals_repo.list_goals(db.session, user_id(), status=status)])


def recommendation_out(row) -> RecommendationOut:
    return RecommendationOut(id=row.id, type=row.type, text=row.text, generated_at=row.generated_at)


def stored_recommendations() -> RecommendationsOut:
    """The latest saved suggestions, without asking the model."""
    rows = goals_repo.list_recommendations(db.session, user_id(), limit=6)
    return RecommendationsOut(items=[recommendation_out(r) for r in rows])


# ---------------------------------------------------------------- assistant


def conversation_out(row, count: int | None = None) -> ConversationOut:
    return ConversationOut(
        id=row.id, title=row.title, created_at=row.created_at, updated_at=row.updated_at,
        message_count=len(row.messages) if count is None else count,
    )


def conversations() -> ConversationListOut:
    # one query for the list and the message counts, however many conversations there are
    rows = chat_repo.conversation_summaries(db.session, user_id())
    return ConversationListOut(items=[conversation_out(c, count) for c, count in rows])


# ------------------------------------------------------------ school events

NEXT_EXAM_KINDS = ("test", "exam", "matura")
NEXT_EXAM_HORIZON = 60  # days ahead the countdown looks


def school_event_out(row) -> SchoolEventOut:
    return SchoolEventOut(id=row.id, date=row.date, kind=row.kind, title=row.title, note=row.note)


def school_events_between(start: date, end: date) -> SchoolEventListOut:
    rows = school_repo.events_between(db.session, user_id(), start, end)
    return SchoolEventListOut(items=[school_event_out(r) for r in rows])


def school_events(month: str | None = None) -> SchoolEventListOut:
    import calendar

    month = month or local_today().strftime("%Y-%m")
    match = MONTH.match(month)
    if not match:
        raise api_error("invalid_input", 400, {"month": "use YYYY-MM"})
    year, mon = int(match.group(1)), int(match.group(2))
    first = date(year, mon, 1)
    return school_events_between(first, date(year, mon, calendar.monthrange(year, mon)[1]))


def next_exam() -> NextExamOut | None:
    today = local_today()
    for row in school_repo.events_between(db.session, user_id(), today, today + timedelta(days=NEXT_EXAM_HORIZON)):
        if row.kind in NEXT_EXAM_KINDS:
            return NextExamOut(
                id=row.id, title=row.title, kind=row.kind, date=row.date, days_left=(row.date - today).days
            )
    return None


# --------------------------------------------------------------- privacy page

APP_LOCK_RELOCK_MINUTES = 5


def privacy_summary() -> PrivacySummaryOut:
    from flask import current_app

    from app.repositories import account as account_repo

    user = current_user._get_current_object()
    return PrivacySummaryOut(
        counts=account_repo.data_counts(db.session, user_id()),
        ai=AiModeOut(local=True, model=current_app.config.get("OLLAMA_MODEL") or "", consent=privacy().ai_consent),
        app_lock=AppLockOut(enabled=bool(user.pin_hash), relock_minutes=APP_LOCK_RELOCK_MINUTES),
    )
