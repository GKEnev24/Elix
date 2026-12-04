"""Everything a user owns: export it, wipe it, or delete the account."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import Session, selectinload

from app.models import (
    AiCache,
    EmotionCorrection,
    Experiment,
    ExperimentDay,
    SchoolEvent,
    ChatMessage,
    Conversation,
    DailyFactors,
    Emotion,
    Goal,
    JournalEntry,
    JournalEntryEmotion,
    JournalEntryTrigger,
    JournalTag,
    MoodEntry,
    MoodEntryEmotion,
    Notification,
    NotificationSettings,
    PasswordResetToken,
    PrivacySettings,
    Recommendation,
    SafetyPlan,
    User,
)

from ._common import NotFound, as_utc, as_uuid
from .factors import factors_dict


def _iso(value):
    return as_utc(value).isoformat() if value is not None else None


def _emotions(links) -> list[dict]:
    return [{"key": link.emotion.key, "intensity": link.intensity} for link in links]


def export_user_data(session: Session, user_id) -> dict:
    """Everything stored about the user as plain JSON-ready data. No password hash."""
    user_id = as_uuid(user_id)
    user = session.get(User, user_id)
    if user is None:
        raise NotFound("user")

    def rows(model, *options, order=None):
        query = sa.select(model).options(*options).where(model.user_id == user_id)
        return session.scalars(query.order_by(order) if order is not None else query)

    privacy = session.get(PrivacySettings, user_id)
    notify = session.get(NotificationSettings, user_id)

    return {
        "profile": {
            "email": user.email,
            "display_name": user.display_name,
            "language": user.language,
            "timezone": user.timezone,
            "age_group": user.age_group,
            "avatar_color": user.avatar_color,
            "created_at": _iso(user.created_at),
        },
        "privacy": None
        if privacy is None
        else {
            "ai_consent": privacy.ai_consent,
            "consent_at": _iso(privacy.consent_at),
            "profile_visibility": privacy.profile_visibility,
            "analytics_opt_in": privacy.analytics_opt_in,
        },
        "notification_settings": None
        if notify is None
        else {
            "enabled": notify.enabled,
            "checkin_enabled": notify.checkin_enabled,
            "checkin_time": notify.checkin_time.isoformat(timespec="minutes"),
            "journal_enabled": notify.journal_enabled,
            "journal_time": notify.journal_time.isoformat(timespec="minutes"),
            "weekly_summary_enabled": notify.weekly_summary_enabled,
            "goal_reminders_enabled": notify.goal_reminders_enabled,
        },
        "custom_emotions": [
            {"key": e.key, "label": e.label, "valence": e.valence, "color": e.color}
            for e in session.scalars(
                sa.select(Emotion).where(Emotion.owner_user_id == user_id).order_by(Emotion.label)
            )
        ],
        "moods": [
            {
                "occurred_at": _iso(m.occurred_at),
                "mood": m.mood,
                "note": m.note,
                "emotions": _emotions(m.emotions),
            }
            for m in rows(MoodEntry, selectinload(MoodEntry.emotions), order=MoodEntry.occurred_at)
        ],
        "journal": [
            {
                "occurred_at": _iso(j.occurred_at),
                "title": j.title,
                "body": j.body,
                "locale": j.locale,
                "emotion_tags": [t.value for t in j.tags if t.tag_type == "emotion"],
                "activity_tags": [t.value for t in j.tags if t.tag_type == "activity"],
                "analysis": None
                if j.ai_status != "ok"
                else {
                    "analyzed_at": _iso(j.analyzed_at),
                    "ai_emotions": _emotions(j.ai_emotions),
                    "triggers": [t.key for t in j.triggers],
                    "stress_factors": list(j.stress_factors),
                    "topics": list(j.topics),
                    "reflection": j.reflection,
                    "suggestions": list(j.suggestions),
                    "crisis": j.crisis,
                },
                "user_emotions": _emotions(j.user_emotions),
                "mood_score": j.mood_score,
            }
            for j in rows(
                JournalEntry,
                selectinload(JournalEntry.emotions),
                selectinload(JournalEntry.triggers),
                selectinload(JournalEntry.tags),
                order=JournalEntry.occurred_at,
            )
        ],
        "daily_factors": [
            {"date": f.date.isoformat(), **factors_dict(f)}
            for f in rows(DailyFactors, order=DailyFactors.date)
        ],
        "goals": [
            {
                "text": g.text,
                "type": g.type,
                "status": g.status,
                "due_date": g.due_date.isoformat() if g.due_date else None,
                "created_at": _iso(g.created_at),
                "completed_at": _iso(g.completed_at),
            }
            for g in rows(Goal, order=Goal.created_at)
        ],
        "recommendations": [
            {
                "type": r.type,
                "text": r.text,
                "generated_at": _iso(r.generated_at),
                "dismissed": r.dismissed,
            }
            for r in rows(Recommendation, order=Recommendation.generated_at)
        ],
        "conversations": [
            {
                "title": c.title,
                "created_at": _iso(c.created_at),
                "messages": [
                    {"role": m.role, "content": m.content, "created_at": _iso(m.created_at),
                     "log": m.log}
                    for m in c.messages
                ],
            }
            for c in rows(
                Conversation, selectinload(Conversation.messages), order=Conversation.created_at
            )
        ],
        "notifications": [
            {
                "type": n.type,
                "text": n.text,
                "created_at": _iso(n.created_at),
                "read_at": _iso(n.read_at),
            }
            for n in rows(Notification, order=Notification.created_at)
        ],
        "ai_results": [
            {
                "kind": a.kind,
                "locale": a.locale,
                "source": a.source,
                "result": a.result,
                "updated_at": _iso(a.updated_at),
            }
            for a in rows(AiCache, order=AiCache.kind)
        ],
        "experiments": [
            {
                "title": x.title,
                "action_text": x.action_text,
                "hypothesis": x.hypothesis,
                "target": x.target,
                "planned_days_per_week": x.planned_days_per_week,
                "start_date": x.start_date.isoformat(),
                "end_date": x.end_date.isoformat(),
                "status": x.status,
                "from_suggestion": x.from_suggestion,
                "days": [{"date": d.date.isoformat(), "done": d.done} for d in x.days],
            }
            for x in rows(Experiment, selectinload(Experiment.days), order=Experiment.start_date)
        ],
        "school_events": [
            {"date": e.date.isoformat(), "kind": e.kind, "title": e.title, "note": e.note}
            for e in rows(SchoolEvent, order=SchoolEvent.date)
        ],
        "emotion_corrections": [
            {
                "ai_emotion_key": c.ai_emotion_key,
                "user_emotion_key": c.user_emotion_key,
                "trigger_words": c.trigger_words,
                "created_at": _iso(c.created_at),
            }
            for c in rows(EmotionCorrection, order=EmotionCorrection.created_at)
        ],
        # a list like the other parts: empty, or the one plan
        "safety_plan": [
            {"warning_signs": p.warning_signs, "coping": p.coping, "distractions": p.distractions,
             "contacts": p.contacts, "reasons": p.reasons, "safe_words": p.safe_words,
             "warning_words": p.warning_words, "updated_at": _iso(p.updated_at)}
            for p in rows(SafetyPlan)
        ],
    }


def data_counts(session: Session, user_id) -> dict[str, int]:
    """How many rows the user has of each kind of data, for the privacy page.

    One small count per table; nothing is loaded.
    """
    uid = as_uuid(user_id)

    def count(model, *where):
        return session.scalar(sa.select(sa.func.count()).select_from(model).where(*where))

    return {
        "moods": count(MoodEntry, MoodEntry.user_id == uid),
        "journal": count(JournalEntry, JournalEntry.user_id == uid),
        "daily_factors": count(DailyFactors, DailyFactors.user_id == uid),
        "conversations": count(Conversation, Conversation.user_id == uid),
        "messages": count(ChatMessage, ChatMessage.conversation_id.in_(
            sa.select(Conversation.id).where(Conversation.user_id == uid))),
        "goals": count(Goal, Goal.user_id == uid),
        "recommendations": count(Recommendation, Recommendation.user_id == uid),
        "notifications": count(Notification, Notification.user_id == uid),
        "custom_emotions": count(Emotion, Emotion.owner_user_id == uid),
        "experiments": count(Experiment, Experiment.user_id == uid),
        "school_events": count(SchoolEvent, SchoolEvent.user_id == uid),
        "emotion_corrections": count(EmotionCorrection, EmotionCorrection.user_id == uid),
        "ai_results": count(AiCache, AiCache.user_id == uid),
        "safety_plan": count(SafetyPlan, SafetyPlan.user_id == uid),
    }


def delete_user_data(session: Session, user_id) -> None:
    """Remove everything the user recorded. The account and its settings stay.

    Child rows are deleted explicitly, so this does not rely on the database
    cascading.
    """
    user_id = as_uuid(user_id)

    def owned(model):
        return sa.select(model.id).where(model.user_id == user_id)

    statements = [
        sa.delete(MoodEntryEmotion).where(MoodEntryEmotion.entry_id.in_(owned(MoodEntry))),
        sa.delete(MoodEntry).where(MoodEntry.user_id == user_id),
        sa.delete(JournalEntryEmotion).where(
            JournalEntryEmotion.entry_id.in_(owned(JournalEntry))
        ),
        sa.delete(JournalEntryTrigger).where(
            JournalEntryTrigger.entry_id.in_(owned(JournalEntry))
        ),
        sa.delete(JournalTag).where(JournalTag.entry_id.in_(owned(JournalEntry))),
        sa.delete(JournalEntry).where(JournalEntry.user_id == user_id),
        sa.delete(DailyFactors).where(DailyFactors.user_id == user_id),
        sa.delete(Goal).where(Goal.user_id == user_id),
        sa.delete(Recommendation).where(Recommendation.user_id == user_id),
        sa.delete(ChatMessage).where(ChatMessage.conversation_id.in_(owned(Conversation))),
        sa.delete(Conversation).where(Conversation.user_id == user_id),
        sa.delete(Notification).where(Notification.user_id == user_id),
        sa.delete(AiCache).where(AiCache.user_id == user_id),
        sa.delete(EmotionCorrection).where(EmotionCorrection.user_id == user_id),
        sa.delete(ExperimentDay).where(ExperimentDay.experiment_id.in_(owned(Experiment))),
        sa.delete(Experiment).where(Experiment.user_id == user_id),
        sa.delete(SchoolEvent).where(SchoolEvent.user_id == user_id),
        sa.delete(Emotion).where(Emotion.owner_user_id == user_id),
        sa.delete(SafetyPlan).where(SafetyPlan.user_id == user_id),
    ]
    for statement in statements:
        session.execute(statement.execution_options(synchronize_session=False))
    session.expire_all()


def delete_user(session: Session, user_id) -> None:
    """Delete the account and everything that belongs to it."""
    user_id = as_uuid(user_id)
    delete_user_data(session, user_id)
    for model in (PasswordResetToken, PrivacySettings, NotificationSettings):
        session.execute(
            sa.delete(model)
            .where(model.user_id == user_id)
            .execution_options(synchronize_session=False)
        )
    session.execute(
        sa.delete(User).where(User.id == user_id).execution_options(synchronize_session=False)
    )
    session.expire_all()
