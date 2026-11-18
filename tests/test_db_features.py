"""Experiments, insight evidence, corrections memory, quick check-ins and school life."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
import sqlalchemy as sa

from app.extensions import db
from app.models import User
from app.models.catalog import MIN_SAMPLE_DAYS
from app.repositories import (
    NotFound,
    account,
    corrections,
    emotions,
    experiments,
    factors,
    insights,
    journal,
    moods,
    school,
    users,
)

TZ = "Europe/Sofia"
MONDAY = date(2026, 3, 2)
ANALYSIS = {
    "emotions": [{"key": "anger", "intensity": 4}, {"key": "stress", "intensity": 3}],
    "triggers": ["school"],
    "reflection": "That sounds hard.",
    "suggestions": [],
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


def new_user(session, name="ana"):
    user = User(email=f"{name}-{uuid.uuid4().hex[:6]}@example.test", password_hash="x",
                display_name=name)
    session.add(user)
    session.flush()
    return user


def at(day, hour=12):
    return datetime(day.year, day.month, day.day, hour - 2, tzinfo=UTC)


def days(n, start=MONDAY):
    return [start + timedelta(days=i) for i in range(n)]


def mood_day(session, user, day, mood):
    moods.create_mood(session, user.id, mood=mood, occurred_at=at(day))


# ---------------------------------------------------------------- experiments


def test_experiment_crud_and_days(session):
    ana = new_user(session)
    x = experiments.create_experiment(session, ana.id, title="Walk", action_text="10 min walk",
                                      start_date=MONDAY, end_date=MONDAY + timedelta(days=13),
                                      planned_days_per_week=4)
    assert x.status == "active" and x.target == "mood_score"
    experiments.set_experiment_day(session, ana.id, x.id, MONDAY, True)
    experiments.set_experiment_day(session, ana.id, x.id, MONDAY, False)  # undone
    experiments.set_experiment_day(session, ana.id, x.id, MONDAY + timedelta(days=1), True)
    with pytest.raises(ValueError):
        experiments.set_experiment_day(session, ana.id, x.id, MONDAY - timedelta(days=1), True)
    session.commit()
    session.expire_all()
    got = experiments.get_experiment(session, ana.id, x.id)
    assert [(d.date, d.done) for d in got.days] == [(MONDAY, False),
                                                    (MONDAY + timedelta(days=1), True)]

    experiments.update_experiment(session, ana.id, x.id, title="Evening walk", hypothesis="h")
    with pytest.raises(KeyError):
        experiments.update_experiment(session, ana.id, x.id, owner="someone")
    with pytest.raises(ValueError):
        experiments.update_experiment(session, ana.id, x.id, status="paused")
    assert [e.title for e in experiments.list_experiments(session, ana.id, status="active")] == [
        "Evening walk"]

    # due: active, covering the day, not done for it yet
    assert experiments.active_experiments_due(session, ana.id, MONDAY) == [got]
    assert experiments.active_experiments_due(session, ana.id, MONDAY + timedelta(days=1)) == []
    assert experiments.active_experiments_due(session, ana.id, MONDAY + timedelta(days=20)) == []

    assert experiments.cancel_experiment(session, ana.id, x.id).status == "cancelled"
    assert experiments.active_experiments_due(session, ana.id, MONDAY) == []
    experiments.delete_experiment(session, ana.id, x.id)
    with pytest.raises(NotFound):
        experiments.get_experiment(session, ana.id, x.id)


@pytest.mark.parametrize("bad", [
    dict(status="paused"), dict(target="happiness"), dict(planned_days_per_week=8),
    dict(end_date=MONDAY - timedelta(days=1)),
])
def test_experiment_constraints(session, bad):
    ana = new_user(session)
    args = dict(title="t", action_text="a", start_date=MONDAY, end_date=MONDAY)
    args.update(bad)
    with pytest.raises(sa.exc.IntegrityError):
        experiments.create_experiment(session, ana.id, **args)


def test_experiment_result_with_and_without_enough_data(session):
    ana = new_user(session)
    window = days(10)
    x = experiments.create_experiment(session, ana.id, title="Walk", action_text="walk",
                                      start_date=window[0], end_date=window[-1])
    for i, day in enumerate(window):
        done = i % 2 == 0
        mood_day(session, ana, day, 5 if done else 2)  # +2 or -1 on the -2..2 scale
        factors.upsert_factors(session, ana.id, day, {"stress_level": 2 if done else 4,
                                                       "sleep_hours": 8 if done else 6})
        experiments.set_experiment_day(session, ana.id, x.id, day, done)
    session.commit()

    r = experiments.experiment_result(session, ana.id, x.id, TZ)
    main = r["target_result"]
    assert (main["n_done"], main["n_other"]) == (5, 5)
    assert (main["mean_done"], main["mean_other"], main["difference"]) == (2.0, -1.0, 3.0)
    assert main["enough_data"] and r["kind"] == "association" and r["min_days"] == MIN_SAMPLE_DAYS
    assert r["measures"]["stress_level"]["difference"] == -2.0
    assert r["measures"]["sleep_hours"]["difference"] == 2.0
    assert (r["done_days"], r["total_days"]) == (5, 10)

    # three days in each group: numbers are shown, but no difference and no conclusion
    short = experiments.create_experiment(session, ana.id, title="s", action_text="s",
                                          start_date=window[0], end_date=window[5])
    for i, day in enumerate(window[:6]):
        experiments.set_experiment_day(session, ana.id, short.id, day, i % 2 == 0)
    r = experiments.experiment_result(session, ana.id, short.id, TZ)["target_result"]
    assert (r["n_done"], r["n_other"], r["enough_data"], r["difference"]) == (3, 3, False, None)

    # a future experiment has no days yet
    future = experiments.create_experiment(session, ana.id, title="f", action_text="f",
                                           start_date=date(2099, 1, 1), end_date=date(2099, 1, 9))
    r = experiments.experiment_result(session, ana.id, future.id, TZ)
    assert r["total_days"] == 0 and not r["target_result"]["enough_data"]


# ------------------------------------------------------------------- insights


def fill_insight_days(session, user, n=28):
    for i, day in enumerate(days(n)):
        good = i % 2 == 0
        mood_day(session, user, day, 5 if good else 1)
        factors.upsert_factors(session, user.id, day, {
            "sleep_hours": 8.5 if good else 5, "stress_level": 2 if good else 5,
            "physical_activity": 40 if good else 0})
        if not good:
            e = journal.create_entry(session, user.id, body="bad day", locale="en",
                                     occurred_at=at(day, 18))
            journal.save_analysis(session, user.id, e.id, ANALYSIS)
    session.commit()


def test_grouped_insights(session):
    ana = new_user(session)
    fill_insight_days(session, ana)
    end = MONDAY + timedelta(days=27)
    sleep = insights.mood_by_sleep(session, ana.id, MONDAY, end, TZ)
    by = {g["group"]: g for g in sleep["groups"]}
    assert by["low"]["n"] == 14 and by["high"]["n"] == 14 and by["ok"]["n"] == 0
    assert by["high"]["avg_mood"] > 1 > -1 > by["low"]["avg_mood"]
    assert sleep["enough_data"] and sleep["difference"] > 2 and sleep["kind"] == "association"
    stress = insights.mood_by_stress(session, ana.id, MONDAY, end, TZ)
    assert stress["difference"] < -2
    exercise = insights.mood_by_exercise(session, ana.id, MONDAY, end, TZ)
    assert {g["group"]: g["n"] for g in exercise["groups"]} == {"none": 14, "some": 0, "active": 14}

    gaps = {g["factor"]: g for g in insights.factor_mood_gaps(session, ana.id, MONDAY, end, TZ)}
    assert gaps["sleep_hours"]["difference"] > 2 and gaps["stress_level"]["difference"] < -2
    assert gaps["social"]["n_low"] == 0 and not gaps["social"]["enough_data"]

    weekdays = insights.mood_by_weekday(session, ana.id, MONDAY, end, TZ)
    assert weekdays["enough_data"] and len(weekdays["groups"]) == 7

    low = insights.low_day_triggers(session, ana.id, MONDAY, end, TZ)
    assert low["n"] == 14 and low["triggers"][0] == {"key": "school", "days": 14, "share": 1.0}


def test_insights_say_when_there_is_not_enough_data(session):
    ana = new_user(session)
    fill_insight_days(session, ana, n=5)
    end = MONDAY + timedelta(days=4)
    sleep = insights.mood_by_sleep(session, ana.id, MONDAY, end, TZ)
    assert not sleep["enough_data"] and sleep["difference"] is None
    assert not insights.low_day_triggers(session, ana.id, MONDAY, end, TZ)["enough_data"]
    trend = insights.recent_trend(session, ana.id, TZ, day=end)
    assert trend["change"] is None and not trend["enough_data"]


def test_trend_and_test_weeks(session):
    ana = new_user(session)
    for i, day in enumerate(days(28)):
        mood_day(session, ana, day, 2 if i >= 14 else 4)
    test_day = MONDAY + timedelta(days=21)
    school.create_event(session, ana.id, day=test_day, kind="test", title="Chemistry")
    factors.upsert_factors(session, ana.id, MONDAY + timedelta(days=10), {"exam_period": "exam"})
    session.commit()
    last = MONDAY + timedelta(days=27)

    trend = insights.recent_trend(session, ana.id, TZ, day=last)
    assert trend["recent"] == {"n": 14, "avg_mood": -1.0}
    assert trend["previous"] == {"n": 14, "avg_mood": 1.0}
    assert trend["change"] == -2.0

    before = insights.mood_before_tests(session, ana.id, MONDAY, last, TZ)
    assert before["events"] == 2 and before["enough_data"]
    assert before["before"]["n"] == 14  # 7 days before each of the two

    bundle = insights.insights_bundle(session, ana.id, TZ, day=last, days=28)
    assert bundle["trend"] == trend and bundle["before_tests"]["events"] == 2
    assert bundle["min_days"] == MIN_SAMPLE_DAYS


# ---------------------------------------------------------------- corrections


def test_corrections_memory(session):
    ana = new_user(session)
    entries = []
    for i in range(3):
        e = journal.create_entry(session, ana.id, body=f"e{i}", locale="bg")
        journal.save_analysis(session, ana.id, e.id, ANALYSIS)
        entries.append(e)

    ai = [("anger", 4), ("stress", 3)]
    rows = corrections.add_emotion_correction(session, ana.id, entries[0].id, ai,
                                              [("disappointment", 4), ("stress", 3)],
                                              trigger_words=["яд ме е"])
    assert [(r.ai_emotion_key, r.user_emotion_key) for r in rows] == [("anger", "disappointment")]
    corrections.add_emotion_correction(session, ana.id, entries[1].id,
                                       [{"key": "anger"}, {"key": "stress"}],
                                       ["disappointment", "stress"])
    # removed two, added none: two separate records
    rows = corrections.add_emotion_correction(session, ana.id, entries[2].id, ai, [])
    assert sorted((r.ai_emotion_key, r.user_emotion_key) for r in rows) == [
        ("anger", None), ("stress", None)]
    # nothing differs: nothing recorded, and the earlier record for that entry is replaced
    assert corrections.add_emotion_correction(session, ana.id, entries[2].id, ai, ai) == []
    session.commit()

    top = corrections.top_corrections(session, ana.id)
    assert top[0]["ai_emotion_key"] == "anger" and top[0]["user_emotion_key"] == "disappointment"
    assert top[0]["count"] == 2 and len(top) == 1
    assert corrections.top_corrections(session, ana.id, limit=0) == []

    # the entry's deletion takes its corrections with it
    journal.delete_entry(session, ana.id, entries[0].id)
    session.commit()
    assert corrections.top_corrections(session, ana.id)[0]["count"] == 1


# ------------------------------------------------------- quick check-in, streak


def test_quick_checkin_and_streak(session):
    ana = new_user(session)
    quick = moods.create_mood(session, ana.id, mood=4, source="quick",
                              emotions=[("joy", 3), ("calm", 2), ("pride", 2)])
    assert quick.source == "quick" and len(quick.emotions) == 3
    assert moods.create_mood(session, ana.id, mood=3).source == "full"
    with pytest.raises(ValueError):
        moods.create_mood(session, ana.id, mood=3, source="quick",
                          emotions=[("joy", 1), ("calm", 1), ("pride", 1), ("gratitude", 1)])
    with pytest.raises(sa.exc.IntegrityError):
        moods.create_mood(session, ana.id, mood=3, source="slow")
    session.rollback()

    bob = new_user(session, "bob")
    today = MONDAY + timedelta(days=20)
    for back in list(range(0, 12)) + [13, 14]:
        mood_day(session, bob, today - timedelta(days=back), 3)
    # a journal entry alone does not count for the check-in streak
    journal.create_entry(session, bob.id, body="x", locale="en",
                         occurred_at=at(today - timedelta(days=12)))
    session.commit()
    assert moods.checkin_streak(session, bob.id, TZ, day=today) == 12
    assert moods.checkin_streak(session, bob.id, TZ, day=today + timedelta(days=1)) == 12
    assert moods.checkin_streak(session, bob.id, TZ, day=today + timedelta(days=2)) == 0


# ------------------------------------------------------------- school and PIN


def test_school_events_and_exam_period(session):
    ana = new_user(session)
    session.commit()
    e = school.create_event(session, ana.id, day=MONDAY, kind="test", title="Maths")
    school.create_event(session, ana.id, day=MONDAY + timedelta(days=30), kind="matura",
                        title="Matura", note="BG")
    assert [x.title for x in school.events_between(session, ana.id, MONDAY,
                                                   MONDAY + timedelta(days=7))] == ["Maths"]
    school.update_event(session, ana.id, e.id, title="Maths test", kind="exam")
    with pytest.raises(KeyError):
        school.update_event(session, ana.id, e.id, owner="someone")
    assert school.get_event(session, ana.id, e.id).kind == "exam"
    school.delete_event(session, ana.id, e.id)
    with pytest.raises(NotFound):
        school.get_event(session, ana.id, e.id)
    with pytest.raises(sa.exc.IntegrityError):
        school.create_event(session, ana.id, day=MONDAY, kind="party", title="x")
    session.rollback()

    row = factors.upsert_factors(session, ana.id, MONDAY, {"exam_period": "matura"})
    assert row.exam_period == "matura" and "exam_period" not in factors.factors_dict(row)
    assert factors.upsert_factors(session, ana.id, MONDAY, {"exam_period": None}).exam_period == "none"
    with pytest.raises(ValueError):
        factors.upsert_factors(session, ana.id, MONDAY, {"exam_period": "quiz"})


def test_pin_hash_and_data_counts(session):
    ana = new_user(session)
    assert users.set_pin_hash(session, ana.id, "hash-of-pin").pin_hash == "hash-of-pin"
    assert users.set_pin_hash(session, ana.id, None).pin_hash is None
    with pytest.raises(NotFound):
        users.set_pin_hash(session, uuid.uuid4(), "x")

    fill_insight_days(session, ana, n=6)
    school.create_event(session, ana.id, day=MONDAY, kind="test", title="t")
    counts = account.data_counts(session, ana.id)
    assert counts["moods"] == 6 and counts["journal"] == 3 and counts["daily_factors"] == 6
    assert counts["school_events"] == 1 and counts["experiments"] == 0
    other = new_user(session, "other")
    assert not any(account.data_counts(session, other.id).values())


def test_correction_hints_for_the_ai(session):
    ana = new_user(session)
    for i, (ai, user, words) in enumerate([
        (["anger"], ["disappointment"], ["кофти"]),
        (["anger"], ["disappointment"], ["кофти", "яд"]),
        (["fear"], ["anxiety"], None),
        (["stress"], [], None),                       # removal: not a hint
        (["joy"], ["joy", "calm"], None),             # addition: not a hint
    ]):
        e = journal.create_entry(session, ana.id, body=f"e{i}", locale="bg")
        corrections.add_emotion_correction(session, ana.id, e.id, ai, user, trigger_words=words)
    other = new_user(session, "other")
    e = journal.create_entry(session, other.id, body="x", locale="bg")
    corrections.add_emotion_correction(session, other.id, e.id, ["anger"], ["fear"])
    session.commit()

    hints = corrections.correction_hints(session, ana.id)
    assert hints == [
        {"ai_key": "anger", "user_key": "disappointment", "count": 2, "word": "кофти"},
        {"ai_key": "fear", "user_key": "anxiety", "count": 1, "word": None},
    ]
    assert len(corrections.correction_hints(session, ana.id, limit=1)) == 1
    assert corrections.correction_hints(session, other.id) == [
        {"ai_key": "anger", "user_key": "fear", "count": 1, "word": None}]
