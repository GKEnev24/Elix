"""Statistics and the dashboard numbers."""

from datetime import datetime, timedelta

from flask import Blueprint, request
from flask_login import current_user, login_required

from app.extensions import db
from app.repositories import journal as journal_repo
from app.repositories import moods as moods_repo
from app.repositories import notifications as notifications_repo
from app.repositories import stats as stats_repo
from app.repositories._common import range_bounds, zone
from app.schemas.stats import (
    CompareWeeksOut,
    CorrelationsOut,
    DashboardOut,
    DistributionOut,
    EmotionCount,
    StatsOverviewOut,
    TodayCheckin,
    TrendOut,
    WeekSummary,
)
from app.services import insights
from app.services.api import api_error, send, user_id
from app.services.motivation import message_for
from app.services.periods import local_today, period_range, user_tz
from app.services.serialize import emotion_scores, journal_item, mood_out

bp = Blueprint("stats", __name__, url_prefix="/api")

PERIODS = ("day", "week", "month")


def _period() -> str:
    period = request.args.get("period", "week")
    if period not in PERIODS:
        raise api_error("invalid_input", 400, {"period": "use day, week or month"})
    return period


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


# ------------------------------------------------------------- statistics


@bp.get("/stats/overview")
@login_required
def overview():
    period = _period()
    first, last, start, end = period_range(period)
    counts = stats_repo.total_entries(db.session, user_id(), start, end)
    summary = stats_repo.period_summary(db.session, user_id(), start, end)
    return send(
        StatsOverviewOut(
            period=period, date_from=first, date_to=last,
            entry_count=counts["journal"], checkin_count=counts["moods"],
            avg_mood=summary["avg_mood"],
            top_emotions=insights.emotion_counts(start, end, top=5),
            top_triggers=insights.trigger_moods(start, end, top=5),
            by_weekday=insights.weekdays(start, end),
            streak_days=insights.streak_days(),
        )
    )


@bp.get("/stats/distribution")
@login_required
def distribution():
    period = _period()
    _, _, start, end = period_range(period)
    return send(
        DistributionOut(
            period=period,
            moods=stats_repo.distribution(db.session, user_id(), start, end),
            emotions=insights.emotion_counts(start, end),
        )
    )


@bp.get("/stats/trend")
@login_required
def trend():
    period = _period()
    bucket = request.args.get("bucket", "day")
    if bucket not in ("day", "week"):
        raise api_error("invalid_input", 400, {"bucket": "use day or week"})
    # a single day has no trend, so "day" shows the last week day by day
    first, last, _, _ = period_range("week" if period == "day" else period)
    points = insights.weekly_trend(first, last) if bucket == "week" else insights.daily_trend(first, last)
    return send(TrendOut(period=period, bucket=bucket, points=points))


def _week(summary: dict) -> WeekSummary:
    return WeekSummary(
        week_start=summary["week_start"], entry_count=summary["count"], avg_mood=summary["avg_mood"],
        top_emotions=[EmotionCount(**e) for e in summary["top_emotions"]],
    )


@bp.get("/stats/compare-weeks")
@login_required
def compare_weeks():
    result = stats_repo.compare_weeks(db.session, user_id(), user_tz(), local_today())
    return send(
        CompareWeeksOut(
            current=_week(result["this_week"]), previous=_week(result["last_week"]),
            mood_delta=result["mood_change"],
        )
    )


@bp.get("/stats/correlations")
@login_required
def correlations():
    period = _period()
    first, last, _, _ = period_range("month" if period == "day" else period)
    return send(CorrelationsOut(period=period, items=insights.correlations(first, last)))


# -------------------------------------------------------------- dashboard


def _greeting(now: datetime) -> str:
    if now.hour < 12:
        return "morning"
    return "afternoon" if now.hour < 18 else "evening"


@bp.get("/dashboard")
@login_required
def dashboard():
    today = local_today()
    tz = user_tz()
    day_start, day_end = range_bounds(today, today, tz)
    _, _, week_start, week_end = period_range("week")
    _, _, month_start, month_end = period_range("month")

    todays = moods_repo.list_moods(db.session, user_id(), start=day_start, end=day_end, limit=1)
    recent, _ = journal_repo.list_entries(db.session, user_id(), limit=3)
    latest_mood = moods_repo.list_moods(db.session, user_id(), limit=1)
    # the newest of: the latest check-in, the latest analysed journal entry
    current: list = []
    candidates = []
    if latest_mood:
        candidates.append((latest_mood[0].occurred_at, emotion_scores(latest_mood[0].emotions)))
    for entry in recent:
        if entry.shown_emotions:
            candidates.append((entry.occurred_at, emotion_scores(entry.shown_emotions)))
            break
    if candidates:
        current = max(candidates, key=lambda c: c[0].replace(tzinfo=None))[1]

    privacy = notifications_repo.get_privacy(db.session, user_id())
    out = DashboardOut(
        display_name=current_user.display_name,
        greeting=_greeting(datetime.now(zone(tz))),
        today=TodayCheckin(done=bool(todays), entry=mood_out(todays[0]) if todays else None),
        current_mood=current,
        recent_entries=[journal_item(e) for e in recent],
        week=insights.period_summary(week_start, week_end),
        month=insights.period_summary(month_start, month_end),
        trend=insights.daily_trend(today - timedelta(days=13), today),
        motivation=message_for(today, _locale()),
        ai_consent=privacy.ai_consent,
        unread_notifications=notifications_repo.unread_count(db.session, user_id()),
    )
    db.session.commit()  # the privacy row may just have been created
    return send(out)
