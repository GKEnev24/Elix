import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
import sqlalchemy as sa

from app.extensions import db
from app.models import (
    DailyFactors,
    Emotion,
    JournalEntry,
    JournalEntryEmotion,
    MoodEntry,
    MoodEntryEmotion,
    User,
)
from app.models.catalog import EMOTIONS
from app.repositories import (
    NotFound,
    UnknownEmotion,
    account,
    chat,
    emotions,
    factors,
    goals,
    journal,
    moods,
    notifications,
    stats,
)

TZ = "Europe/Sofia"

from app.repositories._common import range_bounds  # noqa: E402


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


def make_user(session, name="ana"):
    user = User(email=f"{name}-{uuid.uuid4().hex[:8]}@example.test", password_hash="x",
                display_name=name)
    session.add(user)
    session.flush()
    return user


@pytest.fixture()
def ana(session):
    return make_user(session, "ana")


@pytest.fixture()
def boris(session):
    return make_user(session, "boris")


def at(day: date, hour: int = 12) -> datetime:
    """A moment on a Sofia calendar day, safely away from midnight."""
    return datetime(day.year, day.month, day.day, hour - 2, tzinfo=UTC)


ANALYSIS = {
    "emotions": [{"key": "stress", "intensity": 4}, {"key": "tiredness", "intensity": 2}],
    "triggers": ["school", "not-a-trigger"],
    "stress_factors": ["exam pressure"],
    "topics": ["maths test"],
    "reflection": "That sounds like a heavy day.",
    "suggestions": [{"type": "breathing", "text": "Breathe slowly for a minute."}],
    "crisis": False,
}


# ------------------------------------------------------------------ catalogue


def test_builtin_emotions_are_seeded_once(session):
    assert emotions.ensure_builtin_emotions(session) == 0
    keys = set(session.scalars(sa.select(Emotion.key).where(Emotion.is_builtin.is_(True))))
    assert keys == set(EMOTIONS)


def test_custom_emotions_are_private(session, ana, boris):
    own = emotions.create_custom_emotion(session, ana.id, label="nostalgia", valence=1)
    assert own.key == f"custom:{own.id}"
    assert own in emotions.list_emotions(session, ana.id)
    assert own not in emotions.list_emotions(session, boris.id)
    assert len(emotions.list_emotions(session, boris.id)) == len(EMOTIONS)

    with pytest.raises(UnknownEmotion):
        moods.create_mood(session, boris.id, mood=3, emotions=[(own.key, 3)])
    with pytest.raises(NotFound):
        emotions.delete_custom_emotion(session, boris.id, own.id)


def test_deleting_a_custom_emotion_keeps_the_entries(session, ana):
    own = emotions.create_custom_emotion(session, ana.id, label="nostalgia", valence=1)
    entry = moods.create_mood(session, ana.id, mood=4, emotions=[(own.key, 3), ("joy", 2)])
    session.commit()

    emotions.delete_custom_emotion(session, ana.id, own.id)
    session.commit()
    session.expire_all()
    assert [e.emotion.key for e in moods.get_mood(session, ana.id, entry.id).emotions] == ["joy"]


# ---------------------------------------------------------------- constraints


@pytest.mark.parametrize(
    "build",
    [
        lambda u, joy: MoodEntry(user_id=u.id, mood=6),
        lambda u, joy: MoodEntry(user_id=u.id, mood=0),
        lambda u, joy: Emotion(key="x", valence=3, is_builtin=True, color="#000000"),
        lambda u, joy: Emotion(key="y", valence=1, is_builtin=True, owner_user_id=u.id,
                               color="#000000"),
        lambda u, joy: JournalEntry(user_id=u.id, body="", locale="en"),
        lambda u, joy: JournalEntry(user_id=u.id, body="hi", locale="de"),
        lambda u, joy: JournalEntry(user_id=u.id, body="hi", locale="en", ai_status="maybe"),
        lambda u, joy: JournalEntry(user_id=u.id, body="hi", locale="en", mood_score=2.5),
        lambda u, joy: DailyFactors(user_id=u.id, date=date(2026, 1, 1), sleep_quality=6),
        lambda u, joy: DailyFactors(user_id=u.id, date=date(2026, 1, 1), sleep_hours=25),
        lambda u, joy: User(email="Upper@Example.test", password_hash="x", display_name="U"),
        lambda u, joy: User(email=u.email, password_hash="x", display_name="dup"),
    ],
)
def test_invalid_rows_are_rejected(session, ana, build):
    joy = session.scalar(sa.select(Emotion).where(Emotion.key == "joy"))
    session.commit()
    session.add(build(ana, joy))
    with pytest.raises(sa.exc.IntegrityError):
        session.flush()


def test_intensity_range_is_checked(session, ana):
    joy = session.scalar(sa.select(Emotion).where(Emotion.key == "joy"))
    mood = MoodEntry(user_id=ana.id, mood=3)
    mood.emotions.append(MoodEntryEmotion(emotion=joy, intensity=6))
    session.add(mood)
    with pytest.raises(sa.exc.IntegrityError):
        session.flush()
    session.rollback()

    user = make_user(session)
    entry = JournalEntry(user_id=user.id, body="hi", locale="en")
    entry.emotions.append(JournalEntryEmotion(emotion=joy, intensity=0, source="ai"))
    session.add(entry)
    with pytest.raises(sa.exc.IntegrityError):
        session.flush()


def test_one_factors_row_per_day(session, ana):
    day = date(2026, 3, 2)
    factors.upsert_factors(session, ana.id, day, {"sleep_hours": 6.5, "events": ["test"]})
    row = factors.upsert_factors(session, ana.id, day, {"stress_level": 4})
    assert (row.sleep_hours, row.stress_level, row.events) == (6.5, 4, ["test"])
    assert len(factors.factors_range(session, ana.id, day, day)) == 1

    session.add(DailyFactors(user_id=ana.id, date=day))
    with pytest.raises(sa.exc.IntegrityError):
        session.flush()


# ---------------------------------------------------------------------- moods


def test_mood_crud_and_filters(session, ana):
    day = date(2026, 3, 4)
    first = moods.create_mood(session, ana.id, mood=2, emotions=[("stress", 4)], note="test",
                              occurred_at=at(day))
    moods.create_mood(session, ana.id, mood=5, emotions=[("joy", 5)],
                      occurred_at=at(day + timedelta(days=1)))

    assert [m.mood for m in moods.list_moods(session, ana.id)] == [5, 2]
    assert [m.mood for m in moods.list_moods(session, ana.id, emotion="stress")] == [2]
    assert [m.mood for m in moods.list_moods(session, ana.id, end=at(day, 20))] == [2]

    moods.update_mood(session, ana.id, first.id, mood=3, emotions=[("calm", 2), ("joy", 1)],
                      clear_note=True)
    session.expire_all()
    updated = moods.get_mood(session, ana.id, first.id)
    assert updated.mood == 3 and updated.note is None
    assert sorted(e.emotion.key for e in updated.emotions) == ["calm", "joy"]

    days = moods.calendar_month(session, ana.id, 2026, 3, TZ)
    assert [(d["date"].day, d["count"], d["avg_mood"]) for d in days] == [(4, 1, 3.0), (5, 1, 5.0)]

    moods.delete_mood(session, ana.id, first.id)
    with pytest.raises(NotFound):
        moods.get_mood(session, ana.id, first.id)


# -------------------------------------------------------------------- journal


def test_journal_analysis_and_user_correction(session, ana):
    entry = journal.create_entry(session, ana.id, body="Maths test went badly.", locale="en",
                                 emotion_tags=["stress"], activity_tags=["school", "school"])
    assert entry.ai_status == "none" and entry.mood_score is None
    assert sorted((t.tag_type, t.value) for t in entry.tags) == [
        ("activity", "school"), ("emotion", "stress")]

    journal.save_analysis(session, ana.id, entry.id, ANALYSIS)
    session.expire_all()
    entry = journal.get_entry(session, ana.id, entry.id)
    assert entry.ai_status == "ok" and entry.analyzed_at is not None
    assert [t.key for t in entry.triggers] == ["school"]
    assert entry.mood_score == -1.67  # (-2*4 + -1*2) / 6
    assert entry.topics == ["maths test"] and entry.suggestions[0]["type"] == "breathing"

    # the user corrects it: their version is shown and scored, the AI's is kept
    journal.set_user_emotions(session, ana.id, entry.id, [("disappointment", 3)])
    session.expire_all()
    entry = journal.get_entry(session, ana.id, entry.id)
    assert [e.emotion.key for e in entry.shown_emotions] == ["disappointment"]
    assert len(entry.ai_emotions) == 2 and entry.mood_score == -1.0

    # a new analysis does not overwrite the user's version
    journal.save_analysis(session, ana.id, entry.id, ANALYSIS)
    session.expire_all()
    entry = journal.get_entry(session, ana.id, entry.id)
    assert entry.mood_score == -1.0 and len(entry.user_emotions) == 1

    journal.set_user_emotions(session, ana.id, entry.id, [])
    assert journal.get_entry(session, ana.id, entry.id).mood_score == -1.67

    journal.clear_analysis(session, ana.id, entry.id)
    session.expire_all()
    entry = journal.get_entry(session, ana.id, entry.id)
    assert (entry.ai_status, entry.mood_score, entry.emotions, entry.triggers) == (
        "none", None, [], [])


def test_failed_analysis_keeps_the_entry(session, ana):
    entry = journal.create_entry(session, ana.id, body="text", locale="bg")
    assert journal.mark_analysis_failed(session, ana.id, entry.id).ai_status == "failed"
    with pytest.raises(UnknownEmotion):
        journal.save_analysis(session, ana.id, entry.id,
                              {"emotions": [{"key": "boredom", "intensity": 2}]})


def test_journal_list_search_filters_and_pages(session, ana):
    start = date(2026, 3, 2)
    ids = []
    for i in range(5):
        entry = journal.create_entry(
            session, ana.id, title=f"Day {i}", locale="en",
            body="Контролно по математика" if i == 2 else f"ordinary day {i}",
            occurred_at=at(start + timedelta(days=i)),
            activity_tags=["sport"] if i == 4 else [],
        )
        ids.append(entry.id)
    journal.save_analysis(session, ana.id, ids[0], ANALYSIS)

    page, cursor = journal.list_entries(session, ana.id, limit=2)
    assert [e.id for e in page] == [ids[4], ids[3]] and cursor == str(ids[3])
    page, cursor = journal.list_entries(session, ana.id, limit=2, cursor=cursor)
    assert [e.id for e in page] == [ids[2], ids[1]]
    page, cursor = journal.list_entries(session, ana.id, limit=2, cursor=cursor)
    assert [e.id for e in page] == [ids[0]] and cursor is None

    found = lambda **kw: [e.id for e in journal.list_entries(session, ana.id, **kw)[0]]  # noqa: E731
    assert found(q="математика") == [ids[2]]
    assert found(q="контролно математ") == [ids[2]]  # word starts match too
    assert found(q="100%") == []
    assert found(q="!!!") == []
    assert found(emotion="stress") == [ids[0]]
    assert found(activity="sport") == [ids[4]]
    assert found(start=at(start + timedelta(days=3), 3)) == [ids[4], ids[3]]
    assert [e.id for e in journal.entries_for_emotion(session, ana.id, "stress")] == [ids[0]]
    assert journal.previous_entries(session, ana.id, ids[3]) == [
        journal.get_entry(session, ana.id, ids[0])]


def test_previous_entries_never_include_the_entry_itself(session, ana):
    # one entry with an explicit time, a newer one with the default "now"
    old = journal.create_entry(session, ana.id, body="older", locale="en",
                               occurred_at=datetime.now(UTC) - timedelta(days=1))
    new = journal.create_entry(session, ana.id, body="newer", locale="en")
    for entry in (old, new):
        journal.save_analysis(session, ana.id, entry.id, ANALYSIS)
    session.commit()
    session.expire_all()
    assert [e.id for e in journal.previous_entries(session, ana.id, new.id)] == [old.id]
    assert journal.previous_entries(session, ana.id, old.id) == []


# -------------------------------------------------------------------- scoping


def test_one_user_cannot_touch_another_users_rows(session, ana, boris):
    mood = moods.create_mood(session, ana.id, mood=4, emotions=[("joy", 3)])
    entry = journal.create_entry(session, ana.id, body="private", locale="en")
    journal.save_analysis(session, ana.id, entry.id, ANALYSIS)
    goal = goals.create_goal(session, ana.id, text="sleep earlier")
    conversation = chat.create_conversation(session, ana.id)
    chat.add_message(session, ana.id, conversation.id, role="user", content="hello")
    note = notifications.create_notification(session, ana.id, type="checkin", text="hi")
    factors.upsert_factors(session, ana.id, date(2026, 3, 2), {"sleep_hours": 7})
    session.commit()

    attempts = [
        lambda: moods.get_mood(session, boris.id, mood.id),
        lambda: moods.update_mood(session, boris.id, mood.id, mood=1),
        lambda: moods.delete_mood(session, boris.id, mood.id),
        lambda: journal.get_entry(session, boris.id, entry.id),
        lambda: journal.update_entry(session, boris.id, entry.id, body="hacked"),
        lambda: journal.delete_entry(session, boris.id, entry.id),
        lambda: journal.save_analysis(session, boris.id, entry.id, ANALYSIS),
        lambda: journal.set_user_emotions(session, boris.id, entry.id, [("joy", 1)]),
        lambda: journal.list_entries(session, boris.id, cursor=entry.id),
        lambda: goals.update_goal(session, boris.id, goal.id, status="done"),
        lambda: chat.get_conversation(session, boris.id, conversation.id),
        lambda: chat.add_message(session, boris.id, conversation.id, role="user", content="x"),
        lambda: notifications.mark_read(session, boris.id, note.id),
    ]
    for attempt in attempts:
        with pytest.raises(NotFound):
            attempt()

    far = (datetime(2000, 1, 1, tzinfo=UTC), datetime(2100, 1, 1, tzinfo=UTC))
    assert moods.list_moods(session, boris.id) == []
    assert journal.list_entries(session, boris.id) == ([], None)
    assert journal.list_entries(session, boris.id, q="private") == ([], None)
    assert goals.list_goals(session, boris.id) == []
    assert chat.list_conversations(session, boris.id) == []
    assert notifications.list_notifications(session, boris.id) == []
    assert notifications.unread_count(session, boris.id) == 0
    assert notifications.mark_all_read(session, boris.id) == 0
    assert factors.get_factors(session, boris.id, date(2026, 3, 2)) is None
    assert stats.mood_points(session, boris.id, *far) == []
    assert stats.emotion_frequency(session, boris.id, *far) == []
    assert stats.trigger_mood(session, boris.id, *far) == []
    assert account.export_user_data(session, boris.id)["journal"] == []

    # and nothing of ana's changed
    assert journal.get_entry(session, ana.id, entry.id).body == "private"
    assert goals.get_goal(session, ana.id, goal.id).status == "active"


# --------------------------------------------------- export, wipe and deletion


def fill(session, user):
    own = emotions.create_custom_emotion(session, user.id, label="nostalgia", valence=1)
    moods.create_mood(session, user.id, mood=4, emotions=[("joy", 3), (own.key, 2)])
    entry = journal.create_entry(session, user.id, body="text", locale="en",
                                 activity_tags=["sport"])
    journal.save_analysis(session, user.id, entry.id, ANALYSIS)
    factors.upsert_factors(session, user.id, date(2026, 3, 2), {"sleep_hours": 7})
    goals.create_goal(session, user.id, text="walk")
    goals.add_recommendations(session, user.id, [("breathing", "breathe")])
    conversation = chat.create_conversation(session, user.id)
    chat.add_message(session, user.id, conversation.id, role="user", content="hello there")
    chat.add_message(session, user.id, conversation.id, role="assistant", content="hi")
    notifications.create_notification(session, user.id, type="checkin", text="hi")
    notifications.set_ai_consent(session, user.id, True)
    notifications.get_notification_settings(session, user.id)
    session.commit()


def row_counts(session):
    return {
        table.name: session.scalar(sa.select(sa.func.count()).select_from(table))
        for table in db.metadata.sorted_tables
    }


def test_export_contains_everything_but_no_password(session, ana):
    fill(session, ana)
    data = account.export_user_data(session, ana.id)
    assert data["profile"]["email"] == ana.email
    assert "password" not in str(data).lower()
    assert data["privacy"]["ai_consent"] is True
    assert len(data["moods"][0]["emotions"]) == 2
    assert data["journal"][0]["analysis"]["triggers"] == ["school"]
    assert data["journal"][0]["activity_tags"] == ["sport"]
    assert data["daily_factors"][0]["sleep_hours"] == 7
    assert [m["role"] for m in data["conversations"][0]["messages"]] == ["user", "assistant"]
    assert data["conversations"][0]["title"] == "hello there"
    assert all(data[k] for k in ("custom_emotions", "goals", "recommendations", "notifications"))

    import json
    json.dumps(data)  # plain data only


def test_wiping_data_keeps_the_account_and_other_users(session, ana, boris):
    fill(session, ana)
    fill(session, boris)
    before = row_counts(session)

    account.delete_user_data(session, ana.id)
    session.commit()
    after = row_counts(session)

    kept = {"users", "privacy_settings", "notification_settings", "password_reset_tokens"}
    for table, count in before.items():
        if table == "emotions":
            assert after[table] == count - 1
        elif table in kept:
            assert after[table] == count
        else:
            assert after[table] == count // 2, table
    assert account.export_user_data(session, ana.id)["journal"] == []
    assert len(account.export_user_data(session, boris.id)["journal"]) == 1


@pytest.mark.parametrize("how", ["repository", "database cascade"])
def test_deleting_a_user_removes_everything(session, ana, boris, how):
    fill(session, boris)
    baseline = row_counts(session)
    fill(session, ana)

    if how == "repository":
        account.delete_user(session, ana.id)
    else:
        session.execute(sa.delete(User).where(User.id == ana.id))
    session.commit()
    session.expire_all()

    expected = dict(baseline, users=baseline["users"] - 1)
    assert row_counts(session) == expected
    assert session.get(User, boris.id) is not None


# ----------------------------------------------------------------- statistics


def test_stats(session, ana):
    monday = date(2026, 3, 2)
    start, end = at(monday, 3), at(monday + timedelta(days=14), 3)

    # week 1: low on Wednesday after a short night, good on Saturday
    plan = [
        (0, 3, 7.0, None), (2, 1, 4.5, "stress"), (3, 2, 5.5, "tiredness"),
        (5, 5, 9.0, "joy"), (7, 4, 8.0, "calm"),
    ]
    for offset, mood, sleep, emotion in plan:
        day = monday + timedelta(days=offset)
        moods.create_mood(session, ana.id, mood=mood, occurred_at=at(day),
                          emotions=[(emotion, 4)] if emotion else [])
        factors.upsert_factors(session, ana.id, day, {"sleep_hours": sleep})
    entry = journal.create_entry(session, ana.id, body="test", locale="en",
                                 occurred_at=at(monday + timedelta(days=2), 18))
    journal.save_analysis(session, ana.id, entry.id, ANALYSIS)
    journal.create_entry(session, ana.id, body="not analysed", locale="en",
                         occurred_at=at(monday))

    assert stats.total_entries(session, ana.id, start, end) == {"moods": 5, "journal": 2}
    assert len(stats.mood_points(session, ana.id, start, end)) == 6

    frequency = stats.emotion_frequency(session, ana.id, start, end)
    assert frequency[0] == {"key": "stress", "count": 2, "avg_intensity": 4.0}
    assert {r["key"]: r["count"] for r in frequency} == {
        "stress": 2, "tiredness": 2, "joy": 1, "calm": 1}

    weekdays = stats.weekday_averages(session, ana.id, start, end, TZ)
    assert [w["weekday"] for w in weekdays] == list(range(7))
    assert weekdays[0] == {"weekday": 0, "avg_mood": 0.5, "count": 2}  # (0 + 1) / 2
    assert weekdays[2] == {"weekday": 2, "avg_mood": -1.83, "count": 2}  # (-2 + -1.67) / 2
    assert weekdays[5]["avg_mood"] == 2.0 and weekdays[6]["count"] == 0

    trend = stats.weekly_trend(session, ana.id, start, end, TZ)
    assert [(w["week_start"], w["count"]) for w in trend] == [
        (monday, 5), (monday + timedelta(days=7), 1)]
    assert trend[0]["avg_mood"] == -0.53 and trend[1]["avg_mood"] == 1.0

    daily = stats.daily_mood(session, ana.id, start, end, TZ)
    assert [d["date"].day for d in daily] == [2, 4, 5, 7, 9]

    assert stats.trigger_mood(session, ana.id, start, end) == [
        {"key": "school", "count": 1, "avg_mood": -1.67}]
    assert stats.distribution(session, ana.id, start, end) == {1: 2, 2: 1, 3: 1, 4: 1, 5: 1}

    correlation = {
        c["factor"]: c
        for c in stats.factor_mood_correlation(session, ana.id, monday,
                                               monday + timedelta(days=13), TZ)
    }
    assert correlation["sleep_hours"]["days"] == 5
    assert correlation["sleep_hours"]["r"] > 0.9  # more sleep went with better days
    assert correlation["stress_level"] == {"factor": "stress_level", "r": None, "days": 0}

    weeks = stats.compare_weeks(session, ana.id, TZ, day=monday + timedelta(days=8))
    assert weeks["this_week"]["avg_mood"] == 1.0 and weeks["this_week"]["count"] == 1
    assert weeks["last_week"]["avg_mood"] == -0.53 and weeks["last_week"]["count"] == 5
    assert weeks["mood_change"] == 1.53
    assert weeks["last_week"]["top_emotions"][0]["key"] == "stress"

    empty = stats.compare_weeks(session, ana.id, TZ, day=date(2020, 1, 1))
    assert empty["this_week"]["avg_mood"] is None and empty["mood_change"] is None


class QueryCounter:
    def __init__(self, engine):
        self.engine, self.count = engine, 0

    def _hit(self, *args):
        self.count += 1

    def __enter__(self):
        sa.event.listen(self.engine, "before_cursor_execute", self._hit)
        return self

    def __exit__(self, *exc):
        sa.event.remove(self.engine, "before_cursor_execute", self._hit)


def fill_days(session, user, monday: date, days: int):
    for offset in range(days):
        day = monday + timedelta(days=offset)
        moods.create_mood(session, user.id, mood=1 + offset % 5, occurred_at=at(day, 9),
                          emotions=[("joy" if offset % 2 else "stress", 3)])
        entry = journal.create_entry(session, user.id, body=f"day {offset}", locale="en",
                                     occurred_at=at(day, 18))
        journal.save_analysis(session, user.id, entry.id, ANALYSIS)
        if offset % 3 == 0:
            journal.set_user_emotions(session, user.id, entry.id, [("calm", 2)])
    session.commit()


def test_period_bundle_matches_the_single_functions(session, ana):
    monday = date(2026, 3, 2)
    fill_days(session, ana, monday, 21)
    start, end = at(monday, 3), at(monday + timedelta(days=21), 3)

    bundle = stats.period_bundle(session, ana.id, start, end, TZ)
    assert bundle["counts"] == stats.total_entries(session, ana.id, start, end)
    assert bundle["summary"] == stats.period_summary(session, ana.id, start, end)
    assert bundle["emotion_frequency"] == stats.emotion_frequency(session, ana.id, start, end)
    assert bundle["trigger_mood"] == stats.trigger_mood(session, ana.id, start, end)
    assert bundle["weekday_averages"] == stats.weekday_averages(session, ana.id, start, end, TZ)
    assert bundle["daily_mood"] == stats.daily_mood(session, ana.id, start, end, TZ)
    assert bundle["weekly_trend"] == stats.weekly_trend(session, ana.id, start, end, TZ)
    assert bundle["distribution"] == stats.distribution(session, ana.id, start, end)
    # the user's correction is what is counted, not the AI's version
    keys = {r["key"] for r in bundle["emotion_frequency"]}
    assert "calm" in keys and bundle["counts"] == {"moods": 21, "journal": 21}


def test_queries_do_not_grow_with_history(session, ana):
    monday = date(2026, 3, 2)
    start, end = at(monday, 3), at(monday + timedelta(days=60), 3)
    counts = []
    for days in (3, 30):
        user = make_user(session, f"u{days}")
        fill_days(session, user, monday, days)
        with QueryCounter(db.engine) as q:
            stats.period_bundle(session, user.id, start, end, TZ)
            stats.compare_weeks(session, user.id, TZ, day=monday + timedelta(days=8))
        counts.append(q.count)
    assert counts[0] == counts[1] <= 8, counts


def test_dashboard_bundle(session, ana):
    monday = date(2026, 3, 2)
    fill_days(session, ana, monday, 10)
    notifications.create_notification(session, ana.id, type="checkin", text="hi")
    notifications.set_ai_consent(session, ana.id, True)
    session.commit()
    today_ = monday + timedelta(days=9)
    week = range_bounds(monday + timedelta(days=7), monday + timedelta(days=13), TZ)
    month = range_bounds(date(2026, 3, 1), date(2026, 3, 31), TZ)

    with QueryCounter(db.engine) as q:
        out = stats.dashboard_bundle(
            session, ana.id, tz=TZ, week=week, month=month,
            trend=(today_ - timedelta(days=13), today_),
            today_range=range_bounds(today_, today_, TZ),
        )
    assert q.count <= 12, q.count
    assert out["today_checkin"] is not None and out["today_checkin"] is out["latest_checkin"]
    assert [e.body for e in out["recent_entries"]] == ["day 9", "day 8", "day 7"]
    assert out["week"] == stats.period_summary(session, ana.id, *week)
    assert out["month"] == stats.period_summary(session, ana.id, *month)
    assert out["trend"] == stats.daily_mood(
        session, ana.id, *range_bounds(today_ - timedelta(days=13), today_, TZ), TZ)
    assert out["unread_notifications"] == 1 and out["ai_consent"] is True

    # a day without a check-in yet
    later = today_ + timedelta(days=2)
    out = stats.dashboard_bundle(
        session, ana.id, tz=TZ, week=week, month=month, trend=(later, later),
        today_range=range_bounds(later, later, TZ),
    )
    assert out["today_checkin"] is None and out["latest_checkin"] is not None


def test_streak_and_active_days(session, ana):
    monday = date(2026, 3, 2)
    # Mon and Tue a check-in, Wed an unanalysed journal entry, Thu nothing, Fri to Sun both
    for offset in (0, 1, 4, 5, 6):
        moods.create_mood(session, ana.id, mood=3, occurred_at=at(monday + timedelta(days=offset)))
    for offset in (2, 5):
        journal.create_entry(session, ana.id, body="x", locale="en",
                             occurred_at=at(monday + timedelta(days=offset)))
    session.commit()
    sunday = monday + timedelta(days=6)
    assert stats.active_days(session, ana.id, *range_bounds(monday, sunday, TZ), TZ) == {
        monday + timedelta(days=o) for o in (0, 1, 2, 4, 5, 6)}
    assert stats.streak_days(session, ana.id, TZ, day=sunday) == 3
    # today without a record yet still counts the run up to yesterday
    assert stats.streak_days(session, ana.id, TZ, day=sunday + timedelta(days=1)) == 3
    assert stats.streak_days(session, ana.id, TZ, day=sunday + timedelta(days=2)) == 0
    assert stats.streak_days(session, ana.id, TZ, day=monday + timedelta(days=2)) == 3
    with QueryCounter(db.engine) as q:
        stats.streak_days(session, ana.id, TZ, day=sunday)
    assert q.count == 2


def test_days_follow_the_users_time_zone(session, ana):
    # 23:30 UTC on Monday is already Tuesday in Sofia
    moods.create_mood(session, ana.id, mood=5,
                      occurred_at=datetime(2026, 3, 2, 23, 30, tzinfo=UTC))
    span = (datetime(2026, 3, 1, tzinfo=UTC), datetime(2026, 3, 8, tzinfo=UTC))
    assert stats.daily_mood(session, ana.id, *span, TZ)[0]["date"] == date(2026, 3, 3)
    assert stats.daily_mood(session, ana.id, *span, "UTC")[0]["date"] == date(2026, 3, 2)
    assert moods.calendar_month(session, ana.id, 2026, 3, TZ)[0]["date"] == date(2026, 3, 3)


# ------------------------------------------------------------- the small ones


def test_goals_chat_and_notifications(session, ana):
    goal = goals.create_goal(session, ana.id, text="walk", due_date=date(2026, 3, 2))
    assert goals.goals_due(session, ana.id, date(2026, 3, 5)) == [goal]
    assert goals.update_goal(session, ana.id, goal.id, status="done").completed_at is not None
    assert goals.goals_due(session, ana.id, date(2026, 3, 5)) == []
    assert goals.list_goals(session, ana.id, status="active") == []

    (tip,) = goals.add_recommendations(session, ana.id, [("breathing", "breathe")])
    goals.dismiss_recommendation(session, ana.id, tip.id)
    assert goals.list_recommendations(session, ana.id) == []
    assert goals.list_recommendations(session, ana.id, include_dismissed=True) == [tip]

    conversation = chat.create_conversation(session, ana.id)
    for i in range(5):
        chat.add_message(session, ana.id, conversation.id,
                         role="user" if i % 2 == 0 else "assistant", content=f"m{i}")
    assert len(chat.recent_messages(session, ana.id, conversation.id, limit=3)) == 3
    assert chat.get_conversation(session, ana.id, conversation.id).title == "m0"
    chat.delete_conversation(session, ana.id, conversation.id)
    assert chat.list_conversations(session, ana.id) == []

    assert notifications.has_ai_consent(session, ana.id) is False
    assert notifications.get_privacy(session, ana.id).ai_consent is False
    assert notifications.set_ai_consent(session, ana.id, True).consent_at is not None
    assert notifications.has_ai_consent(session, ana.id) is True
    assert notifications.set_ai_consent(session, ana.id, False).consent_at is None

    first = notifications.create_notification(session, ana.id, type="checkin", text="a")
    notifications.create_notification(session, ana.id, type="goal", text="b")
    assert notifications.unread_count(session, ana.id) == 2
    notifications.mark_read(session, ana.id, first.id)
    assert len(notifications.list_notifications(session, ana.id, unread_only=True)) == 1
    assert notifications.mark_all_read(session, ana.id) == 1
    assert notifications.notified_since(session, ana.id, "goal",
                                        datetime.now(UTC) - timedelta(hours=1))
    assert not notifications.notified_since(session, ana.id, "weekly_summary",
                                            datetime.now(UTC) - timedelta(hours=1))
