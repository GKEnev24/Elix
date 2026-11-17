"""Thin routes over app.ai: analysis, summaries, recommendations, goals, chat.

Every route that sends text to the model checks the user's AI consent first.
"""

from datetime import UTC, datetime, timedelta

from flask import Blueprint, request
from flask_login import current_user, login_required

from app import ai
from app.extensions import db
from app.repositories import NotFound
from app.repositories import chat as chat_repo
from app.repositories import factors as factors_repo
from app.repositories import goals as goals_repo
from app.repositories import journal as journal_repo
from app.schemas.ai import (
    AnalyzeIn,
    AnalyzeOut,
    ChatIn,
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
)
from app.schemas.common import OkOut
from app.schemas.journal import AnalysisOut
from app.services import ai_bridge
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


def _recent_entries(days: int = RECENT_DAYS):
    end = datetime.now(UTC)
    return journal_repo.entries_between(db.session, user_id(), end - timedelta(days=days), end)


def _recent_factors(days: int = RECENT_DAYS):
    end = datetime.now(UTC).date()
    return factors_repo.factors_range(db.session, user_id(), end - timedelta(days=days), end)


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
    with ai_bridge.model_call():
        result = ai.compare_with_previous(
            ai_bridge.entry_input(entry),
            [ai_bridge.entry_input(p) for p in previous],
            _locale(),
            client=ai_bridge.client(),
        )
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
        )
    )


@bp.get("/ai/summary")
@login_required
@ai_bridge.ai_limited
def summary():
    ai_bridge.require_consent()
    period = request.args.get("period", "week")
    if period not in ("week", "month"):
        raise api_error("invalid_input", 400, {"period": "use week or month"})
    first, last, start, end = period_range(period)
    entries = journal_repo.entries_between(db.session, user_id(), start, end)
    factors = factors_repo.factors_range(db.session, user_id(), first, last)
    if not entries:
        return send(SummaryOut(period=period, date_from=first, date_to=last, entry_count=0, text=None))
    with ai_bridge.model_call():
        result = ai.summarize(
            [ai_bridge.entry_input(e) for e in entries], factors, period, _locale(),
            client=ai_bridge.client(),
        )
    return send(
        SummaryOut(
            period=period, date_from=first, date_to=last, entry_count=result.entry_count,
            text=result.text, generated_at=datetime.now(UTC),
        )
    )


@bp.get("/ai/recommendations")
@login_required
@ai_bridge.ai_limited
def recommendations():
    """Fresh suggestions with ?refresh=1, otherwise the latest saved ones."""
    ai_bridge.require_consent()
    saved = goals_repo.list_recommendations(db.session, user_id(), limit=6)
    if saved and request.args.get("refresh") not in ("1", "true"):
        return send(RecommendationsOut(items=[_recommendation(r) for r in saved]))

    entries = _recent_entries()
    profile = {"display_name": current_user.display_name, "age_group": current_user.age_group}
    preferences = {
        "active_goals": [g.text for g in goals_repo.list_goals(db.session, user_id(), status="active")]
    }
    with ai_bridge.model_call():
        result = ai.recommend(
            profile, [ai_bridge.entry_input(e) for e in entries], _recent_factors(),
            preferences, _locale(), client=ai_bridge.client(),
        )
    if result.crisis:
        return send(RecommendationsOut(items=[], crisis=True))
    rows = goals_repo.add_recommendations(
        db.session, user_id(), [(item.type, item.text) for item in result.items]
    )
    db.session.commit()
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
    return RecommendationOut(id=row.id, type=row.type, text=row.text, generated_at=row.generated_at)


# ----------------------------------------------------------------- goals


def _goal(row) -> GoalOut:
    return GoalOut(
        id=row.id, text=row.text, type=row.type, due_date=row.due_date,
        status=row.status, created_at=row.created_at,
    )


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
        id=row.id, role=row.role, content=row.content, created_at=row.created_at, crisis=row.crisis
    )


def _conversation(row, count: int | None = None) -> ConversationOut:
    return ConversationOut(
        id=row.id, title=row.title, created_at=row.created_at, updated_at=row.updated_at,
        message_count=len(row.messages) if count is None else count,
    )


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
    saved = chat_repo.add_message(
        db.session, user_id(), conversation.id, role="assistant", content=answer.text,
        crisis=answer.crisis,
    )
    db.session.commit()
    return send(ChatOut(conversation_id=conversation.id, reply=_message(saved), crisis=answer.crisis))


@bp.get("/ai/conversations")
@login_required
def list_conversations():
    rows = chat_repo.list_conversations(db.session, user_id())
    return send(ConversationListOut(items=[_conversation(c) for c in rows]))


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
