"""Every repository function only ever sees and changes its own user's rows."""

import inspect
import json
from datetime import UTC, date, datetime, timedelta

import pytest
import sqlalchemy as sa

from app.extensions import db
from app.models import PasswordResetToken, User
from app.repositories import (
    NotFound,
    UnknownEmotion,
    account,
    ai_cache,
    chat,
    corrections,
    experiments,
    insights,
    school,
    emotions,
    factors,
    goals,
    journal,
    moods,
    notifications,
    safety,
    stats,
    users,
)

MODULES = (account, ai_cache, chat, corrections, emotions, experiments, factors, goals,
           insights, journal, moods, notifications, safety, school, stats, users)
HASH = "a" * 64
TZ = "Europe/Sofia"
DAY = date(2026, 3, 4)
FAR = (datetime(2000, 1, 1, tzinfo=UTC), datetime(2100, 1, 1, tzinfo=UTC))
ANALYSIS = {
    "emotions": [{"key": "stress", "intensity": 4}],
    "triggers": ["school"],
    "stress_factors": ["exam"],
    "topics": ["maths"],
    "reflection": "That sounds hard.",
    "suggestions": [{"type": "breathing", "text": "Breathe."}],
    "crisis": False,
}


@pytest.fixture()
def session(app):
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        db.create_all()
        emotions.ensure_builtin_emotions(db.session)
        db.session.commit()
        yield db.session
        db.session.rollback()
        db.drop_all()


def new_user(session, name):
    user = User(email=f"{name}@example.test", password_hash="x", display_name=name)
    session.add(user)
    session.flush()
    return user


def fill(session, user) -> dict:
    """One row of everything; returns the ids."""
    at = datetime(DAY.year, DAY.month, DAY.day, 10, tzinfo=UTC)
    own = emotions.create_custom_emotion(session, user.id, label="nostalgia", valence=1)
    mood = moods.create_mood(session, user.id, mood=4, emotions=[("joy", 3), (own.key, 2)],
                             occurred_at=at)
    older = journal.create_entry(session, user.id, body="older entry", locale="en",
                                 occurred_at=at - timedelta(days=1))
    entry = journal.create_entry(session, user.id, body="private words", locale="en",
                                 occurred_at=at, activity_tags=["sport"])
    for e in (older, entry):
        journal.save_analysis(session, user.id, e.id, ANALYSIS)
    factors.upsert_factors(session, user.id, DAY, {"sleep_hours": 7, "stress_level": 3})
    goal = goals.create_goal(session, user.id, text="walk", due_date=DAY)
    (tip,) = goals.add_recommendations(session, user.id, [("breathing", "breathe")])
    conversation = chat.create_conversation(session, user.id)
    chat.add_message(session, user.id, conversation.id, role="user", content="hello")
    note = notifications.create_notification(session, user.id, type="checkin", text="hi")
    notifications.set_ai_consent(session, user.id, True)
    notifications.get_notification_settings(session, user.id)
    session.add(PasswordResetToken(user_id=user.id, token_hash=f"{user.id.hex}",
                                   expires_at=at + timedelta(hours=1)))
    ai_cache.put_ai_cache(session, user.id, "summary_week", "en", HASH,
                          {"text": "A calmer week."}, "model")
    experiment = experiments.create_experiment(
        session, user.id, title="walk", action_text="walk", start_date=DAY,
        end_date=DAY + timedelta(days=6))
    experiments.set_experiment_day(session, user.id, experiment.id, DAY, True)
    event = school.create_event(session, user.id, day=DAY, kind="test", title="maths")
    corrections.add_emotion_correction(session, user.id, entry.id, [("stress", 4)],
                                       [("disappointment", 4)])
    factors.upsert_factors(session, user.id, DAY, {"exam_period": "test"})
    safety.save_plan(session, user.id, {"coping": ["breathe"], "contacts": [{"name": "Mum", "phone": "1"}]})
    session.commit()
    return {"emotion": own.id, "mood": mood.id, "entry": entry.id, "goal": goal.id,
            "tip": tip.id, "conversation": conversation.id, "note": note.id,
            "experiment": experiment.id, "event": event.id}


def snapshot(session, user_id) -> str:
    session.expire_all()
    return json.dumps(account.export_user_data(session, user_id), sort_keys=True, default=str)


# every function Backend may call with another user's ids. Each must raise NotFound.
FOREIGN_IDS = {
    "chat.add_message": lambda s, b, a: chat.add_message(s, b, a["conversation"], role="user",
                                                         content="x"),
    "chat.delete_conversation": lambda s, b, a: chat.delete_conversation(s, b, a["conversation"]),
    "chat.get_conversation": lambda s, b, a: chat.get_conversation(s, b, a["conversation"]),
    "chat.recent_messages": lambda s, b, a: chat.recent_messages(s, b, a["conversation"]),
    "emotions.delete_custom_emotion": lambda s, b, a: emotions.delete_custom_emotion(
        s, b, a["emotion"]),
    "goals.delete_goal": lambda s, b, a: goals.delete_goal(s, b, a["goal"]),
    "goals.dismiss_recommendation": lambda s, b, a: goals.dismiss_recommendation(s, b, a["tip"]),
    "goals.get_goal": lambda s, b, a: goals.get_goal(s, b, a["goal"]),
    "goals.update_goal": lambda s, b, a: goals.update_goal(s, b, a["goal"], status="done"),
    "journal.clear_analysis": lambda s, b, a: journal.clear_analysis(s, b, a["entry"]),
    "journal.delete_entry": lambda s, b, a: journal.delete_entry(s, b, a["entry"]),
    "journal.get_entry": lambda s, b, a: journal.get_entry(s, b, a["entry"]),
    "journal.list_entries": lambda s, b, a: journal.list_entries(s, b, cursor=a["entry"]),
    "journal.mark_analysis_failed": lambda s, b, a: journal.mark_analysis_failed(
        s, b, a["entry"]),
    "journal.previous_entries": lambda s, b, a: journal.previous_entries(s, b, a["entry"]),
    "journal.save_analysis": lambda s, b, a: journal.save_analysis(s, b, a["entry"], ANALYSIS),
    "journal.set_user_emotions": lambda s, b, a: journal.set_user_emotions(
        s, b, a["entry"], [("joy", 1)]),
    "journal.update_entry": lambda s, b, a: journal.update_entry(s, b, a["entry"], body="x"),
    "moods.delete_mood": lambda s, b, a: moods.delete_mood(s, b, a["mood"]),
    "moods.get_mood": lambda s, b, a: moods.get_mood(s, b, a["mood"]),
    "moods.update_mood": lambda s, b, a: moods.update_mood(s, b, a["mood"], mood=1),
    "experiments.get_experiment": lambda s, b, a: experiments.get_experiment(
        s, b, a["experiment"]),
    "experiments.update_experiment": lambda s, b, a: experiments.update_experiment(
        s, b, a["experiment"], title="x"),
    "experiments.cancel_experiment": lambda s, b, a: experiments.cancel_experiment(
        s, b, a["experiment"]),
    "experiments.delete_experiment": lambda s, b, a: experiments.delete_experiment(
        s, b, a["experiment"]),
    "experiments.set_experiment_day": lambda s, b, a: experiments.set_experiment_day(
        s, b, a["experiment"], DAY, False),
    "experiments.experiment_result": lambda s, b, a: experiments.experiment_result(
        s, b, a["experiment"], TZ),
    "school.get_event": lambda s, b, a: school.get_event(s, b, a["event"]),
    "school.update_event": lambda s, b, a: school.update_event(s, b, a["event"], title="x"),
    "school.delete_event": lambda s, b, a: school.delete_event(s, b, a["event"]),
    "corrections.add_emotion_correction": lambda s, b, a: corrections.add_emotion_correction(
        s, b, a["entry"], [("joy", 1)], [("calm", 1)]),
    "notifications.mark_read": lambda s, b, a: notifications.mark_read(s, b, a["note"]),
}

# functions that only read: for a user with no data they return nothing
EMPTY_READS = {
    "account.export_user_data": (
        lambda s, b: {k: v for k, v in account.export_user_data(s, b).items()
                      if k not in ("profile", "privacy", "notification_settings")},
        lambda r: all(v == [] for v in r.values())),
    "chat.list_conversations": (lambda s, b: chat.list_conversations(s, b), lambda r: r == []),
    "safety.get_plan": (lambda s, b: safety.get_plan(s, b), lambda r: r is None),
    "chat.conversation_summaries": (lambda s, b: chat.conversation_summaries(s, b),
                                    lambda r: r == []),
    "ai_cache.get_ai_cache": (lambda s, b: ai_cache.get_ai_cache(s, b, "summary_week", "en"),
                              lambda r: r is None),
    "emotions.custom_valences": (lambda s, b: emotions.custom_valences(s, b), lambda r: r == {}),
    "emotions.list_emotions": (lambda s, b: emotions.list_emotions(s, b),
                               lambda r: all(e.is_builtin for e in r)),
    "factors.factors_range": (lambda s, b: factors.factors_range(s, b, DAY, DAY),
                              lambda r: r == []),
    "factors.get_factors": (lambda s, b: factors.get_factors(s, b, DAY), lambda r: r is None),
    "goals.goals_due": (lambda s, b: goals.goals_due(s, b, DAY), lambda r: r == []),
    "goals.list_goals": (lambda s, b: goals.list_goals(s, b), lambda r: r == []),
    "goals.list_recommendations": (lambda s, b: goals.list_recommendations(
        s, b, include_dismissed=True), lambda r: r == []),
    "journal.entries_between": (lambda s, b: journal.entries_between(s, b, *FAR),
                                lambda r: r == []),
    "journal.entries_for_emotion": (lambda s, b: journal.entries_for_emotion(s, b, "stress"),
                                    lambda r: r == []),
    "journal.has_entry_since": (lambda s, b: journal.has_entry_since(s, b, FAR[0]),
                                lambda r: r is False),
    "moods.has_entry_since": (lambda s, b: moods.has_entry_since(s, b, FAR[0]),
                              lambda r: r is False),
    "journal.list_entries": (lambda s, b: journal.list_entries(s, b, q="private"),
                             lambda r: r == ([], None)),
    "moods.calendar_month": (lambda s, b: moods.calendar_month(s, b, DAY.year, DAY.month, TZ),
                             lambda r: r == []),
    "moods.list_moods": (lambda s, b: moods.list_moods(s, b), lambda r: r == []),
    "notifications.has_ai_consent": (lambda s, b: notifications.has_ai_consent(s, b),
                                     lambda r: r is False),
    "notifications.list_notifications": (lambda s, b: notifications.list_notifications(s, b),
                                         lambda r: r == []),
    "notifications.notified_since": (lambda s, b: notifications.notified_since(
        s, b, "checkin", FAR[0]), lambda r: r is False),
    "notifications.unread_count": (lambda s, b: notifications.unread_count(s, b),
                                   lambda r: r == 0),
    "stats.compare_weeks": (lambda s, b: stats.compare_weeks(s, b, TZ, day=DAY),
                            lambda r: r["this_week"]["count"] == r["last_week"]["count"] == 0),
    "stats.daily_mood": (lambda s, b: stats.daily_mood(s, b, *FAR, TZ), lambda r: r == []),
    "stats.distribution": (lambda s, b: stats.distribution(s, b, *FAR),
                           lambda r: sum(r.values()) == 0),
    "stats.emotion_frequency": (lambda s, b: stats.emotion_frequency(s, b, *FAR),
                                lambda r: r == []),
    "stats.factor_mood_correlation": (lambda s, b: stats.factor_mood_correlation(
        s, b, DAY, DAY, TZ), lambda r: all(c["days"] == 0 for c in r)),
    "stats.mood_points": (lambda s, b: stats.mood_points(s, b, *FAR), lambda r: r == []),
    "stats.period_summary": (lambda s, b: stats.period_summary(s, b, *FAR),
                             lambda r: r["count"] == 0 and r["top_emotions"] == []),
    "stats.total_entries": (lambda s, b: stats.total_entries(s, b, *FAR),
                            lambda r: r == {"moods": 0, "journal": 0}),
    "stats.trigger_mood": (lambda s, b: stats.trigger_mood(s, b, *FAR), lambda r: r == []),
    "stats.weekday_averages": (lambda s, b: stats.weekday_averages(s, b, *FAR, TZ),
                               lambda r: all(w["count"] == 0 for w in r)),
    "stats.weekly_trend": (lambda s, b: stats.weekly_trend(s, b, *FAR, TZ), lambda r: r == []),
    "stats.active_days": (lambda s, b: stats.active_days(s, b, *FAR, TZ), lambda r: r == set()),
    "stats.streak_days": (lambda s, b: stats.streak_days(s, b, TZ, day=DAY), lambda r: r == 0),
    "experiments.list_experiments": (lambda s, b: experiments.list_experiments(s, b),
                                     lambda r: r == []),
    "experiments.active_experiments_due": (
        lambda s, b: experiments.active_experiments_due(s, b, DAY), lambda r: r == []),
    "school.events_between": (lambda s, b: school.events_between(s, b, DAY, DAY),
                              lambda r: r == []),
    "corrections.correction_hints": (lambda s, b: corrections.correction_hints(s, b),
                                     lambda r: r == []),
    "corrections.top_corrections": (lambda s, b: corrections.top_corrections(s, b),
                                    lambda r: r == []),
    "moods.checkin_streak": (lambda s, b: moods.checkin_streak(s, b, TZ, day=DAY),
                             lambda r: r == 0),
    "account.data_counts": (lambda s, b: account.data_counts(s, b),
                            lambda r: not any(r.values())),
    "insights.mood_by_sleep": (lambda s, b: insights.mood_by_sleep(s, b, DAY, DAY, TZ),
                               lambda r: r["n"] == 0),
    "insights.mood_by_stress": (lambda s, b: insights.mood_by_stress(s, b, DAY, DAY, TZ),
                                lambda r: r["n"] == 0),
    "insights.mood_by_exercise": (lambda s, b: insights.mood_by_exercise(s, b, DAY, DAY, TZ),
                                  lambda r: r["n"] == 0),
    "insights.factor_mood_gaps": (lambda s, b: insights.factor_mood_gaps(s, b, DAY, DAY, TZ),
                                  lambda r: all(g["n_low"] + g["n_high"] == 0 for g in r)),
    "insights.mood_by_weekday": (lambda s, b: insights.mood_by_weekday(s, b, DAY, DAY, TZ),
                                 lambda r: r["n"] == 0),
    "insights.low_day_triggers": (lambda s, b: insights.low_day_triggers(s, b, DAY, DAY, TZ),
                                  lambda r: r["n"] == 0),
    "insights.recent_trend": (lambda s, b: insights.recent_trend(s, b, TZ, day=DAY),
                              lambda r: r["recent"]["n"] == r["previous"]["n"] == 0),
    "insights.mood_before_tests": (lambda s, b: insights.mood_before_tests(s, b, DAY, DAY, TZ),
                                   lambda r: r["events"] == 0 and r["before"]["n"] == 0),
    "insights.insights_bundle": (lambda s, b: insights.insights_bundle(s, b, TZ, day=DAY),
                                 lambda r: r["sleep"]["n"] == 0 and r["trend"]["recent"]["n"] == 0
                                 and r["before_tests"]["events"] == 0),
    "stats.period_bundle": (
        lambda s, b: stats.period_bundle(s, b, *FAR, TZ),
        lambda r: r["counts"] == {"moods": 0, "journal": 0} and r["daily_mood"] == []
        and r["emotion_frequency"] == [] and r["trigger_mood"] == []),
    "stats.dashboard_bundle": (
        lambda s, b: stats.dashboard_bundle(
            s, b, tz=TZ, week=FAR, month=FAR, trend=(DAY, DAY), today_range=FAR),
        lambda r: r["today_checkin"] is None and r["latest_checkin"] is None
        and r["recent_entries"] == [] and r["week"]["count"] == 0
        and r["unread_notifications"] == 0 and r["ai_consent"] is False),
}

# functions that write only for the calling user; run as boris, ana must not change
OWN_WRITES = {
    "account.delete_user_data": lambda s, b: account.delete_user_data(s, b),
    "chat.create_conversation": lambda s, b: chat.create_conversation(s, b),
    "emotions.create_custom_emotion": lambda s, b: emotions.create_custom_emotion(
        s, b, label="nostalgia", valence=-1),
    "factors.upsert_factors": lambda s, b: factors.upsert_factors(s, b, DAY, {"sleep_hours": 3}),
    "goals.add_recommendations": lambda s, b: goals.add_recommendations(s, b, [("habit", "x")]),
    "goals.create_goal": lambda s, b: goals.create_goal(s, b, text="mine"),
    "journal.create_entry": lambda s, b: journal.create_entry(s, b, body="mine", locale="bg"),
    "moods.create_mood": lambda s, b: moods.create_mood(s, b, mood=1),
    "notifications.create_notification": lambda s, b: notifications.create_notification(
        s, b, type="goal", text="x"),
    "notifications.get_notification_settings": lambda s, b: (
        notifications.get_notification_settings(s, b)),
    "notifications.get_privacy": lambda s, b: notifications.get_privacy(s, b),
    "notifications.mark_all_read": lambda s, b: notifications.mark_all_read(s, b),
    "notifications.set_ai_consent": lambda s, b: notifications.set_ai_consent(s, b, False),
    "users.add_reset_token": lambda s, b: users.add_reset_token(
        s, b, "boris-token", datetime.now(UTC) + timedelta(hours=1)),
    "users.use_reset_tokens": lambda s, b: users.use_reset_tokens(s, b),
    "ai_cache.put_ai_cache": lambda s, b: ai_cache.put_ai_cache(
        s, b, "summary_week", "en", "b" * 64, {"text": "boris"}, "model"),
    "ai_cache.delete_ai_cache": lambda s, b: ai_cache.delete_ai_cache(s, b),
    "experiments.create_experiment": lambda s, b: experiments.create_experiment(
        s, b, title="mine", action_text="mine", start_date=DAY, end_date=DAY),
    "school.create_event": lambda s, b: school.create_event(
        s, b, day=DAY, kind="exam", title="mine"),
    "users.set_pin_hash": lambda s, b: users.set_pin_hash(s, b, "pin-hash"),
    "safety.save_plan": lambda s, b: safety.save_plan(s, b, {"reasons": ["mine"]}),
    "account.delete_user": lambda s, b: account.delete_user(s, b),  # last: removes boris
}

# not tied to a user (sign-in, reset links, the reminder job), or only formats a
# row the caller already has. Their behaviour is tested below and in the other files.
NOT_USER_SCOPED = {"emotions.ensure_builtin_emotions", "emotions.emotions_by_key",
                   "factors.factors_dict", "factors.delete_factors",
                   "users.get_by_email", "users.find_reset_token",
                   "notifications.users_for_reminders", "ai_cache.is_fresh",
                   "safety.plan_dict"}


def test_every_public_function_is_in_this_file():
    names = {
        f"{module.__name__.rsplit('.', 1)[1]}.{name}"
        for module in MODULES
        for name, fn in inspect.getmembers(module, inspect.isfunction)
        if fn.__module__ == module.__name__ and not name.startswith("_")
    }
    covered = set(FOREIGN_IDS) | set(EMPTY_READS) | set(OWN_WRITES) | NOT_USER_SCOPED
    assert names - covered == set(), "add these to the scoping test"


@pytest.mark.parametrize("name", sorted(FOREIGN_IDS))
def test_another_users_ids_are_not_found(session, name):
    ana, boris = new_user(session, "ana"), new_user(session, "boris")
    ids = fill(session, ana)
    before = snapshot(session, ana.id)
    with pytest.raises(NotFound):
        FOREIGN_IDS[name](session, boris.id, ids)
    session.rollback()
    assert snapshot(session, ana.id) == before


@pytest.mark.parametrize("name", sorted(EMPTY_READS))
def test_reads_never_show_another_users_rows(session, name):
    ana, boris = new_user(session, "ana"), new_user(session, "boris")
    fill(session, ana)
    read, is_empty = EMPTY_READS[name]
    assert is_empty(read(session, boris.id))


def test_writes_for_one_user_leave_the_other_alone(session):
    ana, boris = new_user(session, "ana"), new_user(session, "boris")
    fill(session, ana)
    ana_id, boris_id = ana.id, boris.id
    before = snapshot(session, ana_id)
    for name, write in OWN_WRITES.items():
        write(session, boris_id)
        session.commit()
        assert snapshot(session, ana_id) == before, name
    assert session.get(User, boris_id) is None


def test_another_users_custom_emotion_cannot_be_used(session):
    ana, boris = new_user(session, "ana"), new_user(session, "boris")
    own = emotions.create_custom_emotion(session, ana.id, label="nostalgia", valence=1)
    entry = journal.create_entry(session, boris.id, body="x", locale="en")
    with pytest.raises(UnknownEmotion):
        moods.create_mood(session, boris.id, mood=3, emotions=[(own.key, 2)])
    with pytest.raises(UnknownEmotion):
        journal.set_user_emotions(session, boris.id, entry.id, [(own.key, 2)])
    with pytest.raises(UnknownEmotion):
        emotions.emotions_by_key(session, boris.id, [own.key])


def test_delete_factors_only_touches_own_day(session):
    ana, boris = new_user(session, "ana"), new_user(session, "boris")
    fill(session, ana)
    assert factors.delete_factors(session, boris.id, DAY) is False
    assert factors.get_factors(session, ana.id, DAY) is not None


# ------------------------------------------------------------------ accounts and reminders


def test_users_and_reset_tokens(session):
    ana, boris = new_user(session, "ana"), new_user(session, "boris")
    assert users.get_by_email(session, "  ANA@Example.TEST ") == ana
    assert users.get_by_email(session, "nobody@example.test") is None

    soon = datetime.now(UTC) + timedelta(hours=1)
    users.add_reset_token(session, ana.id, "a1", soon)
    users.add_reset_token(session, ana.id, "a2", soon)
    users.add_reset_token(session, ana.id, "old", datetime.now(UTC) - timedelta(minutes=1))
    users.add_reset_token(session, boris.id, "b1", soon)
    session.commit()

    assert users.find_reset_token(session, "a1").user_id == ana.id
    assert users.find_reset_token(session, "old") is None  # expired
    assert users.find_reset_token(session, "missing") is None

    assert users.use_reset_tokens(session, ana.id) == 3
    assert users.find_reset_token(session, "a1") is None
    assert users.find_reset_token(session, "a2") is None
    assert users.find_reset_token(session, "b1") is not None  # boris's stays valid
    assert users.use_reset_tokens(session, ana.id) == 0


def test_entry_since_checks(session):
    ana = new_user(session, "ana")
    at = datetime(2026, 3, 4, 10, tzinfo=UTC)
    moods.create_mood(session, ana.id, mood=3, occurred_at=at)
    journal.create_entry(session, ana.id, body="x", locale="en", occurred_at=at)
    for module in (moods, journal):
        assert module.has_entry_since(session, ana.id, at) is True  # the same moment counts
        assert module.has_entry_since(session, ana.id, at + timedelta(seconds=1)) is False


def test_users_for_reminders(session):
    plain = new_user(session, "plain")  # never opened settings: defaults apply
    on = new_user(session, "on")
    notifications.get_notification_settings(session, on.id)
    off = new_user(session, "off")
    notifications.get_notification_settings(session, off.id).enabled = False
    gone = new_user(session, "gone")
    gone.is_active = False
    session.commit()

    result = notifications.users_for_reminders(session)
    assert sorted(u.display_name for u, _ in result) == ["on", "plain"]
    assert dict((u.display_name, s) for u, s in result)["plain"] is None
    assert dict((u.display_name, s) for u, s in result)["on"].enabled is True


# ------------------------------------------------------------- AI cache and conversations


def test_ai_cache_upsert_freshness_and_consent(session):
    ana = new_user(session, "ana")
    ai_cache.put_ai_cache(session, ana.id, "summary_week", "bg", HASH, {"text": "v1"}, "model")
    first = ai_cache.get_ai_cache(session, ana.id, "summary_week", "bg")
    first_id = first.id
    # same kind and locale: replaced in place, not added
    ai_cache.put_ai_cache(session, ana.id, "summary_week", "bg", "c" * 64, {"text": "v2"},
                          "model")
    ai_cache.put_ai_cache(session, ana.id, "summary_week", "en", HASH, {"text": "en"}, "model")
    ai_cache.put_ai_cache(session, ana.id, "recommendations", "bg", HASH, {"items": []},
                          "fallback", expires_at=datetime.now(UTC) + timedelta(minutes=10))
    session.commit()
    row = ai_cache.get_ai_cache(session, ana.id, "summary_week", "bg")
    assert row.id == first_id and row.result == {"text": "v2"}
    assert ai_cache.get_ai_cache(session, ana.id, "summary_month", "bg") is None

    assert ai_cache.is_fresh(row, "c" * 64) and not ai_cache.is_fresh(row, HASH)
    assert not ai_cache.is_fresh(None, HASH)
    fallback = ai_cache.get_ai_cache(session, ana.id, "recommendations", "bg")
    assert ai_cache.is_fresh(fallback, HASH)
    assert not ai_cache.is_fresh(fallback, HASH, now=datetime.now(UTC) + timedelta(minutes=11))

    assert ai_cache.delete_ai_cache(session, ana.id, kind="recommendations") == 1
    notifications.set_ai_consent(session, ana.id, True)
    session.commit()
    assert ai_cache.get_ai_cache(session, ana.id, "summary_week", "en") is not None
    # withdrawing consent forgets everything the model produced
    notifications.set_ai_consent(session, ana.id, False)
    session.commit()
    assert ai_cache.get_ai_cache(session, ana.id, "summary_week", "en") is None
    assert ai_cache.get_ai_cache(session, ana.id, "summary_week", "bg") is None


@pytest.mark.parametrize("bad", [
    dict(kind="summary_year"), dict(locale="de"), dict(source="guess"), dict(input_hash="short"),
])
def test_ai_cache_constraints(session, bad):
    ana = new_user(session, "ana")
    args = dict(kind="summary_week", locale="bg", input_hash=HASH, result={}, source="model")
    args.update(bad)
    # put flushes, so the check constraint fires right away
    with pytest.raises(sa.exc.IntegrityError):
        ai_cache.put_ai_cache(session, ana.id, args["kind"], args["locale"],
                              args["input_hash"], args["result"], args["source"])
    session.rollback()


def test_conversation_summaries_count_without_loading(session):
    ana = new_user(session, "ana")
    empty = chat.create_conversation(session, ana.id, title="empty")
    busy = chat.create_conversation(session, ana.id)
    for i in range(4):
        chat.add_message(session, ana.id, busy.id, role="user", content=f"m{i}")
    session.commit()
    session.expire_all()
    rows = chat.conversation_summaries(session, ana.id)
    assert {c.id: n for c, n in rows} == {busy.id: 4, empty.id: 0}
    # messages were not loaded
    assert all("messages" not in c.__dict__ for c, _ in rows)


# ---------------------------------------------------- export and deletion cover every table

# table -> where its rows appear in the export. Reset tokens are secrets, never exported.
EXPORTED = {
    "users": "profile",
    "privacy_settings": "privacy",
    "notification_settings": "notification_settings",
    "emotions": "custom_emotions",
    "mood_entries": "moods",
    "mood_entry_emotions": "moods",
    "journal_entries": "journal",
    "journal_entry_emotions": "journal",
    "journal_entry_triggers": "journal",
    "journal_tags": "journal",
    "daily_factors": "daily_factors",
    "goals": "goals",
    "recommendations": "recommendations",
    "conversations": "conversations",
    "chat_messages": "conversations",
    "notifications": "notifications",
    "ai_cache": "ai_results",
    "experiments": "experiments",
    "experiment_days": "experiments",
    "school_events": "school_events",
    "emotion_corrections": "emotion_corrections",
    "safety_plans": "safety_plan",
}
NOT_EXPORTED = {"password_reset_tokens"}


def test_export_covers_every_table(session):
    tables = {t.name for t in db.metadata.sorted_tables}
    assert tables == set(EXPORTED) | NOT_EXPORTED, "map new tables in EXPORTED"

    ana = new_user(session, "ana")
    fill(session, ana)
    data = account.export_user_data(session, ana.id)
    assert set(data) == set(EXPORTED.values())
    assert all(data[key] for key in data), [k for k in data if not data[k]]
    # the nested rows are there too
    assert data["moods"][0]["emotions"] and data["conversations"][0]["messages"]
    journal_entry = [j for j in data["journal"] if j["body"] == "private words"][0]
    assert journal_entry["analysis"]["ai_emotions"] and journal_entry["analysis"]["triggers"]
    assert journal_entry["activity_tags"] == ["sport"]
    assert "token" not in json.dumps(data, default=str) and "password" not in json.dumps(
        data, default=str).lower()


def counts_for(session, user_id) -> dict:
    """Rows per table that belong to the user, directly or through a parent row."""
    uid = user_id
    q = {
        "users": "SELECT count(*) FROM users WHERE id = :u",
        "emotions": "SELECT count(*) FROM emotions WHERE owner_user_id = :u",
        "mood_entry_emotions": "SELECT count(*) FROM mood_entry_emotions x JOIN mood_entries p"
                               " ON p.id = x.entry_id WHERE p.user_id = :u",
        "journal_entry_emotions": "SELECT count(*) FROM journal_entry_emotions x JOIN"
                                  " journal_entries p ON p.id = x.entry_id WHERE p.user_id = :u",
        "journal_entry_triggers": "SELECT count(*) FROM journal_entry_triggers x JOIN"
                                  " journal_entries p ON p.id = x.entry_id WHERE p.user_id = :u",
        "journal_tags": "SELECT count(*) FROM journal_tags x JOIN journal_entries p"
                        " ON p.id = x.entry_id WHERE p.user_id = :u",
        "experiment_days": "SELECT count(*) FROM experiment_days x JOIN experiments p"
                           " ON p.id = x.experiment_id WHERE p.user_id = :u",
        "chat_messages": "SELECT count(*) FROM chat_messages x JOIN conversations p"
                         " ON p.id = x.conversation_id WHERE p.user_id = :u",
    }
    result = {}
    for table in db.metadata.sorted_tables:
        sql = q.get(table.name, f"SELECT count(*) FROM {table.name} WHERE user_id = :u")
        result[table.name] = session.scalar(sa.text(sql), {"u": uid})
    return result


def test_wipe_and_delete_cover_every_table(session):
    ana, boris = new_user(session, "ana"), new_user(session, "boris")
    fill(session, ana)
    fill(session, boris)
    ana_id, boris_id = ana.id, boris.id
    if db.engine.dialect.name == "sqlite":  # uuids are stored without dashes there
        ana_id, boris_id = ana_id.hex, boris_id.hex
    boris_before = counts_for(session, boris_id)
    assert all(boris_before.values()), "fill() must put a row in every table"

    account.delete_user_data(session, ana.id)
    session.commit()
    kept = {"users", "privacy_settings", "notification_settings", "password_reset_tokens"}
    after_wipe = counts_for(session, ana_id)
    assert {t for t, n in after_wipe.items() if n} == kept

    account.delete_user(session, ana.id)
    session.commit()
    assert not any(counts_for(session, ana_id).values())
    assert counts_for(session, boris_id) == boris_before


def test_chat_log_is_stored_and_exported(session):
    ana = new_user(session, "ana")
    conversation = chat.create_conversation(session, ana.id)
    chat.add_message(session, ana.id, conversation.id, role="user", content="Rough day at school")
    log = {"event": "maths test", "people": ["Mira"],
           "emotions": [{"key": "stress", "intensity": 4}], "triggers": ["school"], "energy": 2}
    chat.add_message(session, ana.id, conversation.id, role="assistant", content="That sounds hard.",
                     log=log)
    chat.add_message(session, ana.id, conversation.id, role="assistant", content="No note here.")
    with pytest.raises(ValueError):
        chat.add_message(session, ana.id, conversation.id, role="user", content="x", log=log)
    session.commit()
    session.expire_all()

    messages = chat.get_conversation(session, ana.id, conversation.id).messages
    assert [m.log for m in messages] == [None, log, None]
    exported = account.export_user_data(session, ana.id)["conversations"][0]["messages"]
    assert [m["log"] for m in exported] == [None, log, None]
