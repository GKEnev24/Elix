"""Mood entries, mood calendar and the emotion list."""

import re

from flask import Blueprint, request
from flask_login import login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.repositories import NotFound, UnknownEmotion
from app.repositories import emotions as emotions_repo
from app.repositories import moods as moods_repo
from app.schemas.common import OkOut
from app.schemas.moods import (
    CalendarDay,
    EmotionCreateIn,
    EmotionListOut,
    MoodCalendarOut,
    MoodCreateIn,
    MoodListOut,
    MoodListQuery,
    MoodUpdateIn,
)
from app.services.api import api_error, body, query, send, user_id
from app.services.periods import day_range, local_today, user_tz
from app.services.serialize import emotion_out, mood_out

bp = Blueprint("moods", __name__, url_prefix="/api")

MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def _pairs(scores) -> list[tuple[str, int]]:
    return [(s.key, s.intensity) for s in scores]


# ---------------------------------------------------------------- moods


@bp.get("/moods")
@login_required
def list_moods():
    q = query(MoodListQuery)
    try:
        offset = int(q.cursor) if q.cursor else 0
    except ValueError:
        raise api_error("invalid_input", 400, {"cursor": "invalid cursor"}) from None
    start, end = day_range(q.date_from, q.date_to)
    rows = moods_repo.list_moods(
        db.session, user_id(), start=start, end=end, emotion=q.emotion,
        limit=q.limit + 1, offset=offset,
    )
    valences = emotions_repo.custom_valences(db.session, user_id())
    page = rows[: q.limit]
    next_cursor = str(offset + q.limit) if len(rows) > q.limit else None
    return send(MoodListOut(items=[mood_out(r, valences) for r in page], next_cursor=next_cursor))


@bp.post("/moods")
@login_required
def create_mood():
    data = body(MoodCreateIn)
    try:
        entry = moods_repo.create_mood(
            db.session, user_id(), mood=data.mood, emotions=_pairs(data.emotions),
            note=data.note or None, occurred_at=data.occurred_at,
        )
    except UnknownEmotion:
        db.session.rollback()
        raise api_error("unknown_emotion", 400, {"emotions": "unknown emotion"}) from None
    db.session.commit()
    return send(mood_out(entry), 201)


def _get(entry_id: str):
    try:
        return moods_repo.get_mood(db.session, user_id(), entry_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None


@bp.get("/moods/<entry_id>")
@login_required
def get_mood(entry_id: str):
    return send(mood_out(_get(entry_id)))


@bp.patch("/moods/<entry_id>")
@login_required
def update_mood(entry_id: str):
    data = body(MoodUpdateIn)
    _get(entry_id)
    sent = data.model_fields_set
    try:
        entry = moods_repo.update_mood(
            db.session, user_id(), entry_id,
            mood=data.mood,
            emotions=_pairs(data.emotions) if data.emotions is not None else None,
            note=data.note or None,
            clear_note="note" in sent and not data.note,
            occurred_at=data.occurred_at,
        )
    except UnknownEmotion:
        db.session.rollback()
        raise api_error("unknown_emotion", 400, {"emotions": "unknown emotion"}) from None
    db.session.commit()
    return send(mood_out(entry))


@bp.delete("/moods/<entry_id>")
@login_required
def delete_mood(entry_id: str):
    _get(entry_id)
    moods_repo.delete_mood(db.session, user_id(), entry_id)
    db.session.commit()
    return send(OkOut())


@bp.get("/moods/calendar")
@login_required
def calendar():
    month = request.args.get("month") or local_today().strftime("%Y-%m")
    match = MONTH.match(month)
    if not match:
        raise api_error("invalid_input", 400, {"month": "use YYYY-MM"})
    days = moods_repo.calendar_month(
        db.session, user_id(), int(match.group(1)), int(match.group(2)), user_tz()
    )
    return send(
        MoodCalendarOut(
            month=month,
            days=[
                CalendarDay(
                    date=d["date"], count=d["count"], avg_mood=d["avg_mood"],
                    top_emotion=d["emotions"][0] if d["emotions"] else None,
                )
                for d in days
            ],
        )
    )


# -------------------------------------------------------------- emotions


@bp.get("/emotions")
@login_required
def list_emotions():
    rows = emotions_repo.list_emotions(db.session, user_id())
    return send(EmotionListOut(items=[emotion_out(e) for e in rows]))


@bp.post("/emotions")
@login_required
def create_emotion():
    data = body(EmotionCreateIn)
    # "Носталгия" and "носталгия" are the same emotion
    wanted = " ".join(data.name.split()).casefold()
    taken = {
        " ".join((e.label or "").split()).casefold()
        for e in emotions_repo.list_emotions(db.session, user_id())
        if not e.is_builtin
    }
    if wanted in taken:
        raise api_error("invalid_input", 409, {"name": "you already have an emotion with this name"})
    try:
        emotion = emotions_repo.create_custom_emotion(
            db.session, user_id(), label=data.name, valence=data.valence, color=data.color
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise api_error("invalid_input", 409, {"name": "you already have an emotion with this name"}) from None
    return send(emotion_out(emotion), 201)


@bp.delete("/emotions/<emotion_id>")
@login_required
def delete_emotion(emotion_id: str):
    try:
        emotions_repo.delete_custom_emotion(db.session, user_id(), emotion_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None
    db.session.commit()
    return send(OkOut())
