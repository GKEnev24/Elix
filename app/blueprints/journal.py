"""Journal entries with search and filters. Private to their author."""

from flask import Blueprint
from flask_login import login_required

from app.extensions import db
from app.repositories import NotFound, UnknownEmotion
from app.repositories import journal as journal_repo
from app.schemas.common import OkOut
from app.schemas.journal import (
    AnalysisConfirmIn,
    JournalCreateIn,
    JournalListOut,
    JournalListQuery,
    JournalUpdateIn,
)
from app.services import ai_bridge
from app.services.api import api_error, body, query, send, user_id
from app.services.periods import day_range
from app.services.serialize import journal_item, journal_out

bp = Blueprint("journal", __name__, url_prefix="/api/journal")


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


def _get(entry_id: str):
    try:
        return journal_repo.get_entry(db.session, user_id(), entry_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None


@bp.get("")
@login_required
def list_entries():
    q = query(JournalListQuery)
    start, end = day_range(q.date_from, q.date_to)
    try:
        rows, next_cursor = journal_repo.list_entries(
            db.session, user_id(), q=q.q, start=start, end=end,
            emotion=q.emotion, activity=q.activity, cursor=q.cursor, limit=q.limit,
        )
    except (NotFound, ValueError):
        raise api_error("invalid_input", 400, {"cursor": "invalid cursor"}) from None
    return send(JournalListOut(items=[journal_item(e) for e in rows], next_cursor=next_cursor))


@bp.post("")
@login_required
@ai_bridge.ai_limited
def create_entry():
    data = body(JournalCreateIn)
    entry = journal_repo.create_entry(
        db.session, user_id(),
        body=data.body, locale=data.locale or _locale(), title=data.title or None,
        occurred_at=data.occurred_at,
        emotion_tags=data.emotion_tags, activity_tags=data.activity_tags,
    )
    db.session.commit()
    # analysed right away only when the user has agreed to it
    if ai_bridge.has_consent():
        entry = ai_bridge.analyze_and_store(entry)
    return send(journal_out(entry), 201)


@bp.get("/<entry_id>")
@login_required
def get_entry(entry_id: str):
    return send(journal_out(_get(entry_id)))


@bp.patch("/<entry_id>")
@login_required
@ai_bridge.ai_limited
def update_entry(entry_id: str):
    data = body(JournalUpdateIn)
    entry = _get(entry_id)
    text_changed = data.body is not None and data.body != entry.body
    sent = data.model_fields_set
    entry = journal_repo.update_entry(
        db.session, user_id(), entry_id,
        title=data.title or None,
        clear_title="title" in sent and not data.title,
        body=data.body,
        occurred_at=data.occurred_at,
        emotion_tags=data.emotion_tags,
        activity_tags=data.activity_tags,
    )
    db.session.commit()
    # new text means the old analysis no longer fits it
    if text_changed:
        if ai_bridge.has_consent():
            entry = ai_bridge.analyze_and_store(entry)
        elif entry.ai_status != "none":
            entry = journal_repo.clear_analysis(db.session, user_id(), entry_id)
            db.session.commit()
    return send(journal_out(entry))


@bp.delete("/<entry_id>")
@login_required
def delete_entry(entry_id: str):
    _get(entry_id)
    journal_repo.delete_entry(db.session, user_id(), entry_id)
    db.session.commit()
    return send(OkOut())


# -------------------------------------------------------------- analysis


@bp.post("/<entry_id>/analyze")
@login_required
@ai_bridge.ai_limited
def analyze_entry(entry_id: str):
    """Run (or run again) the analysis of a saved entry."""
    ai_bridge.require_consent()
    entry = ai_bridge.analyze_and_store(_get(entry_id))
    if entry.ai_status != "ok":
        raise api_error("ai_unavailable", 503)
    return send(journal_out(entry))


@bp.post("/<entry_id>/analysis/confirm")
@login_required
def confirm_analysis(entry_id: str):
    """Accept the AI's emotions as they are, or replace them with the user's version."""
    data = body(AnalysisConfirmIn)
    entry = _get(entry_id)
    if entry.ai_status != "ok":
        raise api_error("not_found", 404)
    if data.emotions is None:
        pairs = [(link.emotion.key, link.intensity) for link in entry.ai_emotions]
    else:
        pairs = [(e.key, e.intensity) for e in data.emotions]
    try:
        entry = journal_repo.set_user_emotions(db.session, user_id(), entry_id, pairs)
    except UnknownEmotion:
        db.session.rollback()
        raise api_error("unknown_emotion", 400, {"emotions": "unknown emotion"}) from None
    db.session.commit()
    return send(journal_out(entry))
