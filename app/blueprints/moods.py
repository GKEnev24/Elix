"""Mood entries, mood calendar and the emotion list."""

from flask import Blueprint, request
from flask_login import login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.repositories import NotFound, UnknownEmotion
from app.repositories import emotions as emotions_repo
from app.repositories import moods as moods_repo
from app.schemas.common import OkOut
from app.schemas.moods import CheckinIn, CheckinOut, EmotionCreateIn, MoodCreateIn, MoodListQuery, MoodUpdateIn
from app.services import insights, views
from app.services.periods import local_today, user_tz
from app.repositories._common import range_bounds
from app.services.api import api_error, body, query, send, user_id
from app.services.serialize import emotion_out, mood_out

bp = Blueprint("moods", __name__, url_prefix="/api")


def _pairs(scores) -> list[tuple[str, int]]:
    return [(s.key, s.intensity) for s in scores]


# ---------------------------------------------------------------- moods


@bp.get("/moods")
@login_required
def list_moods():
    return send(views.moods(query(MoodListQuery)))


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
    return send(views.mood_calendar(request.args.get("month") or None))


# -------------------------------------------------------------- emotions


@bp.get("/emotions")
@login_required
def list_emotions():
    return send(views.emotions())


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


# ------------------------------------------------------------- quick check-in


@bp.post("/checkin")
@login_required
def quick_checkin():
    """One tap: a mood (1-5), up to three emotions, an optional note. Answers with the new streak."""
    data = body(CheckinIn)
    try:
        entry = moods_repo.create_mood(
            db.session, user_id(), mood=data.mood, emotions=_pairs(data.emotions),
            note=data.note or None, occurred_at=data.occurred_at, source="quick",
        )
    except UnknownEmotion:
        db.session.rollback()
        raise api_error("unknown_emotion", 400, {"emotions": "unknown emotion"}) from None
    db.session.commit()
    today = local_today()
    start, end = range_bounds(today, today, user_tz())
    today_count = len(moods_repo.list_moods(db.session, user_id(), start=start, end=end, limit=100))
    return send(CheckinOut(entry=mood_out(entry), streak_days=insights.streak_days(), today_count=today_count), 201)
