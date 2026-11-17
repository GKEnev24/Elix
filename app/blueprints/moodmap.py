"""Mood Map data: emotion wheel, frequencies, changes over time, activity links."""

from datetime import timedelta

from flask import Blueprint, request
from flask_login import login_required

from app.extensions import db
from app.models.catalog import is_builtin_emotion, is_custom_emotion
from app.repositories import journal as journal_repo
from app.repositories import moods as moods_repo
from app.repositories._common import range_bounds
from app.schemas.stats import EmotionEntriesOut, EmotionEntry, MoodMapOut
from app.services import insights
from app.services.api import api_error, send, user_id
from app.services.periods import local_today, period_range, previous_range, user_tz
from app.services.serialize import excerpt

bp = Blueprint("moodmap", __name__, url_prefix="/api/moodmap")

ENTRY_LIMIT = 50
LOOKBACK_DAYS = 90


@bp.get("")
@login_required
def mood_map():
    period = request.args.get("period", "week")
    if period not in ("week", "month"):
        raise api_error("invalid_input", 400, {"period": "use week or month"})
    first, last, start, end = period_range(period)
    prev_start, prev_end = previous_range(period)
    slices = insights.wheel(start, end)
    counts = sum(s.count for s in slices)
    return send(
        MoodMapOut(
            period=period, date_from=first, date_to=last,
            entry_count=counts,
            wheel=slices,
            changes=insights.emotion_changes(slices, prev_start, prev_end),
            trend=insights.daily_trend(first, last),
            triggers=insights.trigger_moods(start, end),
            by_weekday=insights.weekdays(start, end),
            activity_links=insights.activity_links(first, last),
        )
    )


@bp.get("/emotion/<path:key>")
@login_required
def emotion_entries(key: str):
    """Journal entries and check-ins tied to one emotion, newest first."""
    if not (is_builtin_emotion(key) or is_custom_emotion(key)):
        raise api_error("unknown_emotion", 404)
    today = local_today()
    start, end = range_bounds(today - timedelta(days=LOOKBACK_DAYS - 1), today, user_tz())

    items: list[EmotionEntry] = []
    for entry in journal_repo.entries_for_emotion(db.session, user_id(), key, start=start, end=end, limit=ENTRY_LIMIT):
        intensity = next((x.intensity for x in entry.shown_emotions if x.emotion.key == key), 0)
        items.append(
            EmotionEntry(
                kind="journal", id=entry.id, occurred_at=entry.occurred_at, intensity=intensity,
                title=entry.title, excerpt=excerpt(entry.body, 140),
            )
        )
    for mood in moods_repo.list_moods(db.session, user_id(), start=start, end=end, emotion=key, limit=ENTRY_LIMIT):
        intensity = next((x.intensity for x in mood.emotions if x.emotion.key == key), 0)
        items.append(
            EmotionEntry(
                kind="mood", id=mood.id, occurred_at=mood.occurred_at, intensity=intensity,
                excerpt=excerpt(mood.note, 140) if mood.note else None,
            )
        )
    items.sort(key=lambda i: i.occurred_at, reverse=True)
    items = items[:ENTRY_LIMIT]
    avg = round(sum(i.intensity for i in items) / len(items), 2) if items else 0.0
    return send(EmotionEntriesOut(key=key, count=len(items), avg_intensity=avg, items=items))
