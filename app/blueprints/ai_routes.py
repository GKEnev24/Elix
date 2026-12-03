"""Thin routes over app.ai: analysis, summaries, recommendations, goals, chat.

Every route that sends text to the model checks the user's AI consent first.
"""

from datetime import UTC, datetime, timedelta

from flask import Blueprint, request
from flask_login import current_user, login_required

from app import ai
from pydantic import ValidationError

from app.models.catalog import mood_score
from app.repositories import UnknownEmotion
from app.repositories import emotions as emotions_repo
from app.repositories import moods as moods_repo
from app.services.serialize import mood_out
from app.extensions import db, limiter
from app.repositories import NotFound
from app.repositories import chat as chat_repo
from app.repositories import factors as factors_repo
from app.repositories import goals as goals_repo
from app.repositories import journal as journal_repo
from app.schemas.ai import (
    AnalyzeIn,
    AnalyzeOut,
    ChatIn,
    ChatLog,
    ChatLogSaveIn,
    ChatMessageOut,
    ChatOut,
    CompareOut,
    ConversationDetailOut,
    ConversationListOut,
    ConversationOut,
    GoalCreateIn,
    GoalListOut,
    GoalOut,
    GoalUpdateIn,
    RecommendationOut,
    RecommendationsOut,
    SummaryOut,
    TranslateIn,
    TranslateOut,
    WhatIfIn,
    WhatIfOut,
)
from app.schemas.common import OkOut
from app.schemas.journal import AnalysisOut
from app.services import ai_bridge, ai_results, views
from app.services.api import api_error, body, send, user_id
from app.services.periods import period_range
from app.services.serialize import check_crisis

bp = Blueprint("ai_routes", __name__, url_prefix="/api")

RECENT_DAYS = 14


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


class _NoModel:
    """A model client that is never available, so the AI functions use their fixed wording."""

    def chat_json(self, messages, schema):
        raise ai.ModelUnavailable("fixed wording requested")

    chat_text = chat_json


def _recent_entries(days: int = RECENT_DAYS):
    end = datetime.now(UTC)
    return journal_repo.entries_between(db.session, user_id(), end - timedelta(days=days), end)


def _recent_factors(days: int = RECENT_DAYS):
    end = datetime.now(UTC).date()
    return factors_repo.factors_range(db.session, user_id(), end - timedelta(days=days), end)


# -------------------------------------------------------------- what would happen if…?


@bp.post("/ai/whatif")
@login_required
@ai_bridge.ai_limited
def what_if():
    """The practice simulator: an analysis of the chosen reaction. Nothing is stored.

    Without AI consent, or when the model is busy or fails, the answer written in
    advance comes back instead, so the simulator always works.
    """
    from app.ai import whatif

    data = body(WhatIfIn)
    locale = data.locale or _locale()
    own = (data.own or "").strip() or None
    try:
        scenario, option = whatif.find(locale, data.scenario, data.option)
    except whatif.UnknownScenario:
        raise api_error("not_found", 404) from None
    if option is None and own is None:
        raise api_error("invalid_input", 400)

    result = whatif.prepared(locale, scenario, option)
    if whatif.is_crisis(own):
        return send(WhatIfOut(**result, crisis=True))
    if ai_bridge.has_consent():
        try:
            with ai_bridge.ai_slot():
                result = whatif.analyse(locale, scenario, option, own, client=ai_bridge.client())
        except (ai_bridge.AIBusy, ai.AIError):
            pass  # the prepared answer stays
    return send(WhatIfOut(**result))


# -------------------------------------------------------------- translation


@bp.post("/ai/translate")
@login_required
@limiter.limit("40 per minute; 600 per day", key_func=ai_bridge.user_key, scope="ai-translate")
def translate():
    """The user's own texts in the page language (a Bulgarian entry in the English interface)."""
    ai_bridge.require_consent()
    data = body(TranslateIn)
    try:
        with ai_bridge.model_call():
            items = ai.translate_texts(data.items, data.target, client=ai_bridge.client())
    except getattr(ai, "ModelBusy", ()):
        raise api_error("ai_busy", 503) from None
    except ai.AIError:
        raise api_error("ai_unavailable", 503) from None
    return send(TranslateOut(items=items))


# -------------------------------------------------------------- analysis


@bp.post("/ai/analyze")
@login_required
@ai_bridge.ai_limited
def analyze():
    """Analyse a text without saving it."""
    ai_bridge.require_consent()
    data = body(AnalyzeIn)
    try:
        with ai_bridge.model_call():
            result = ai_bridge.analyze_text(data.text, data.locale or _locale())
    except getattr(ai, "ModelBusy", ()):
        raise api_error("ai_busy", 503) from None
    except (ai.AIError, ValueError):
        raise api_error("ai_unavailable", 503) from None
    emotions = [{"key": e.key, "intensity": e.intensity} for e in result.emotions]
    return send(
        AnalyzeOut(
            analysis=AnalysisOut(
                emotions=emotions,
                ai_emotions=emotions,
                triggers=[t for t in result.triggers],
                stress_factors=result.stress_factors,
                topics=result.topics,
                mood_score=result.mood_score,
                reflection=result.reflection,
                suggestions=[] if result.crisis else [s.model_dump() for s in result.suggestions],
                crisis=result.crisis,
                disclaimer_shown=True,
            )
        )
    )


@bp.get("/ai/compare")
@login_required
@ai_bridge.ai_limited
def compare():
    ai_bridge.require_consent()
    entry_id = request.args.get("entry_id", "")
    try:
        entry = journal_repo.get_entry(db.session, user_id(), entry_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None
    if entry.ai_status != "ok":
        raise api_error("not_found", 404)
    previous = [
        p
        for p in journal_repo.previous_entries(db.session, user_id(), entry.id, limit=6)
        if p.id != entry.id
    ][:5]
    args = (ai_bridge.entry_input(entry), [ai_bridge.entry_input(p) for p in previous], _locale())
    if request.args.get("wording") == "model":
        # only on an explicit request: the model rewords the comparison (graphics memory, seconds)
        with ai_bridge.model_call():
            result = ai.compare_with_previous(*args, client=ai_bridge.client())
    else:
        # default: the same numbers in fixed sentences, instant, no model
        result = ai.compare_with_previous(*args, client=_NoModel())
    return send(
        CompareOut(
            entry_id=entry.id,
            previous_count=result.previous_count,
            mood_delta=result.mood_delta,
            trend=result.trend,
            stress_direction=result.stress_direction,
            new_emotions=result.new_emotions,
            new_topics=result.new_topics,
            repeated_triggers=result.repeated_triggers,
            text=result.text,
            text_source="model" if result.source == "model" else "template",
        )
    )


@bp.get("/ai/summary")
@login_required
@ai_bridge.ai_limited
def summary():
    """The stored summary while it still fits the data, otherwise a new one (then stored)."""
    ai_bridge.require_consent()
    period = request.args.get("period", "week")
    if period not in ("week", "month"):
        raise api_error("invalid_input", 400, {"period": "use week or month"})
    out = ai_results.fresh_summary(period)
    result = out["result"]
    count = result.get("entry_count", 0)
    return send(
        SummaryOut(
            period=period, date_from=out["first"], date_to=out["last"], entry_count=count,
            text=result.get("text") if count else None,
            generated_at=out["generated_at"] if count else None,
        )
    )


@bp.get("/ai/recommendations")
@login_required
@ai_bridge.ai_limited
def recommendations():
    """The saved suggestions while they still fit the data; new ones when it changed or with ?refresh=1."""
    ai_bridge.require_consent()
    force = request.args.get("refresh") in ("1", "true")
    rows, crisis = ai_results.fresh_recommendations(force=force)
    if crisis:
        return send(RecommendationsOut(items=[], crisis=True))
    return send(RecommendationsOut(items=[_recommendation(r) for r in rows]))


@bp.post("/ai/recommendations/<recommendation_id>/dismiss")
@login_required
def dismiss_recommendation(recommendation_id: str):
    try:
        goals_repo.dismiss_recommendation(db.session, user_id(), recommendation_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None
    db.session.commit()
    return send(OkOut())


def _recommendation(row) -> RecommendationOut:
    return views.recommendation_out(row)


# ----------------------------------------------------------------- goals


def _goal(row) -> GoalOut:
    return views.goal_out(row)


@bp.get("/goals")
@login_required
def list_goals():
    status = request.args.get("status") or None
    if status not in (None, "active", "done", "dropped"):
        raise api_error("invalid_input", 400, {"status": "unknown status"})
    rows = goals_repo.list_goals(db.session, user_id(), status=status)
    return send(GoalListOut(items=[_goal(g) for g in rows]))


@bp.post("/goals")
@login_required
def create_goal():
    data = body(GoalCreateIn)
    row = goals_repo.create_goal(
        db.session, user_id(), text=data.text, type=data.type, due_date=data.due_date
    )
    db.session.commit()
    return send(_goal(row), 201)


@bp.patch("/goals/<goal_id>")
@login_required
def update_goal(goal_id: str):
    data = body(GoalUpdateIn)
    try:
        row = goals_repo.update_goal(
            db.session, user_id(), goal_id,
            text=data.text, status=data.status, due_date=data.due_date,
            clear_due_date="due_date" in data.model_fields_set and data.due_date is None,
        )
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None
    db.session.commit()
    return send(_goal(row))


@bp.delete("/goals/<goal_id>")
@login_required
def delete_goal(goal_id: str):
    try:
        goals_repo.delete_goal(db.session, user_id(), goal_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None
    db.session.commit()
    return send(OkOut())


# ------------------------------------------------------------- assistant


def _message(row) -> ChatMessageOut:
    return ChatMessageOut(
        id=row.id, role=row.role, content=row.content, created_at=row.created_at, crisis=row.crisis,
        log=_stored_log(getattr(row, "log", None)),
    )


def _stored_log(raw) -> ChatLog | None:
    """A stored log, checked again (its shape is not enforced by the database); None if not usable."""
    if not raw:
        return None
    try:
        return ChatLog.model_validate(raw)
    except ValidationError:
        return None


def _conversation(row, count: int | None = None) -> ConversationOut:
    return views.conversation_out(row, count)


def _get_conversation(conversation_id):
    try:
        return chat_repo.get_conversation(db.session, user_id(), conversation_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None


@bp.post("/ai/chat")
@login_required
@ai_bridge.ai_limited
def chat():
    ai_bridge.require_consent()
    data = body(ChatIn)

    if data.conversation_id is None:
        title = " ".join(data.message.split())[:60]
        conversation = chat_repo.create_conversation(db.session, user_id(), title=title)
        history = []
    else:
        conversation = _get_conversation(data.conversation_id)
        history = [
            {"role": m.role, "content": m.content}
            for m in chat_repo.recent_messages(db.session, user_id(), conversation.id, limit=20)
        ]

    entries = _recent_entries(30)
    context = {
        "display_name": current_user.display_name,
        "patterns": ai.find_patterns([ai_bridge.entry_input(e) for e in entries]) if entries else None,
        "goals": [g.text for g in goals_repo.list_goals(db.session, user_id(), status="active")],
    }
    with ai_bridge.model_call():
        answer = ai.reply(history, data.message, context, _locale(), client=ai_bridge.client())

    chat_repo.add_message(
        db.session, user_id(), conversation.id, role="user", content=data.message,
        crisis=check_crisis(data.message) or answer.crisis,
    )
    log = _chat_log(answer)
    saved = chat_repo.add_message(
        db.session, user_id(), conversation.id, role="assistant", content=answer.text,
        crisis=answer.crisis, log=log.model_dump(mode="json") if log else None,
    )
    db.session.commit()
    return send(
        ChatOut(conversation_id=conversation.id, reply=_message(saved), crisis=answer.crisis, log=log)
    )


def _chat_log(answer) -> ChatLog | None:
    """The reply's log as the API sends it; dropped in a crisis and when nothing valid is left."""
    raw = getattr(answer, "log", None)
    if raw is None or answer.crisis:
        return None
    try:
        return ChatLog.model_validate(raw.model_dump(mode="json"))
    except ValidationError:
        # app.ai already checks every key; this only guards the API shape
        return None


@bp.post("/ai/chat/log")
@login_required
def save_chat_log():
    """Keep a chat log as a mood check-in, so it counts in the statistics and the Mood Map."""
    data = body(ChatLogSaveIn)
    if not data.emotions and data.energy is None and data.mood is None:
        raise api_error("invalid_input", 400, {"emotions": "give at least one emotion, the energy or the mood"})
    pairs = [(e.key, e.intensity) for e in data.emotions]
    mood = data.mood
    if mood is None and pairs:
        score = mood_score(pairs, emotions_repo.custom_valences(db.session, user_id()))
        mood = max(1, min(5, round(score + 3)))  # -2..2 onto 1..5
    if mood is None:
        mood = data.energy
    note = data.event.strip()
    if data.people:
        note = f"{note} ({', '.join(data.people)})" if note else ", ".join(data.people)
    try:
        entry = moods_repo.create_mood(
            db.session, user_id(), mood=mood, emotions=pairs, note=note[:500] or None,
            occurred_at=data.occurred_at,
        )
    except UnknownEmotion:
        db.session.rollback()
        raise api_error("unknown_emotion", 400, {"emotions": "unknown emotion"}) from None
    db.session.commit()
    return send(mood_out(entry), 201)


@bp.get("/ai/conversations")
@login_required
def list_conversations():
    return send(views.conversations())


@bp.get("/ai/conversations/<conversation_id>")
@login_required
def get_conversation(conversation_id: str):
    row = _get_conversation(conversation_id)
    out = ConversationDetailOut(
        **_conversation(row).model_dump(), messages=[_message(m) for m in row.messages]
    )
    return send(out)


@bp.delete("/ai/conversations/<conversation_id>")
@login_required
def delete_conversation(conversation_id: str):
    try:
        chat_repo.delete_conversation(db.session, user_id(), conversation_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None
    db.session.commit()
    return send(OkOut())
