from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa

from app.extensions import db
from app.models import JournalEntry, User
from app.models.catalog import EMOTIONS, SUGGESTION_TYPES, TRIGGERS
from app.repositories import account, stats
from app.seed import DAYS, DEMO_EMAIL, run_seed, set_demo_password
from app.seed.entries import GOOD, MIXED, SCHOOL, SLEEP, SUGGESTIONS


@pytest.fixture()
def session(app):
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        db.create_all()
        yield db.session
        db.session.rollback()
        db.drop_all()


DEMO_PASSWORD = "test-only-demo-password"


@pytest.fixture()
def demo(session, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", DEMO_PASSWORD)
    run_seed(session)
    return session.scalar(sa.select(User).where(User.email == DEMO_EMAIL))


def test_production_skips_the_demo_unless_asked(session, monkeypatch):
    from app.seed import demo_wanted

    monkeypatch.delenv("ELIX_ENABLE_DEMO", raising=False)
    assert demo_wanted(production=False, flag=False) is True
    assert demo_wanted(production=True, flag=False) is False
    assert demo_wanted(production=True, flag=True) is True
    monkeypatch.setenv("ELIX_ENABLE_DEMO", "1")
    assert demo_wanted(production=True, flag=False) is True

    result = run_seed(session, with_demo=False)
    assert result["demo_skipped"] and result["emotions_added"] == len(EMOTIONS)
    assert session.scalar(sa.select(User).where(User.email == DEMO_EMAIL)) is None


def test_seed_command_in_production(app, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", DEMO_PASSWORD)
    monkeypatch.delenv("ELIX_ENABLE_DEMO", raising=False)
    with app.app_context():
        db.create_all()
    app.config["PRODUCTION"] = True
    runner = app.test_cli_runner()
    try:
        out = runner.invoke(args=["seed"]).output
        assert "demo user skipped" in out
        with app.app_context():
            assert db.session.scalar(sa.select(User).where(User.email == DEMO_EMAIL)) is None
        out = runner.invoke(args=["seed", "--with-demo"]).output
        assert "Demo user ready" in out
    finally:
        with app.app_context():
            db.session.remove()
            db.drop_all()


def test_no_known_password_without_env(session, monkeypatch):
    from werkzeug.security import check_password_hash

    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    first = run_seed(session)["generated_password"]
    second = run_seed(session, reset_demo=True)["generated_password"]
    assert first and second and first != second and len(first) >= 12
    user = session.scalar(sa.select(User).where(User.email == DEMO_EMAIL))
    assert check_password_hash(user.password_hash, second)

    monkeypatch.setenv("DEMO_PASSWORD", "from-the-env-file")
    assert set_demo_password(session, "from-the-env-file")
    assert check_password_hash(user.password_hash, "from-the-env-file")


def test_no_password_is_written_in_the_code():
    import pathlib
    import re

    root = pathlib.Path(__file__).resolve().parents[1]
    for folder in ("app/seed", "app/models", "app/repositories", "migrations"):
        for path in (root / folder).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            assert not re.search(r"generate_password_hash\(\s*['\"]", text), path
            assert not re.search(r"PASSWORD\s*=\s*['\"][^'\"]+['\"]", text), path


def period():
    now = datetime.now(UTC)
    return now - timedelta(days=DAYS + 1), now + timedelta(minutes=1)


def test_templates_use_only_catalogue_keys():
    for template in SCHOOL + SLEEP + GOOD + MIXED:
        locale, text, emotions, triggers, _, _, reflection, types = template
        assert locale in SUGGESTIONS and text and reflection
        assert 1 <= len(emotions) <= 4 and 1 <= len(triggers) <= 3
        assert all(key in EMOTIONS and 1 <= i <= 5 for key, i in emotions)
        assert set(triggers) <= set(TRIGGERS)
        assert len(types) == 2 and set(types) <= set(SUGGESTION_TYPES)
    for texts in SUGGESTIONS.values():
        assert set(texts) == set(SUGGESTION_TYPES)


def test_checkin_emotions_fit_the_day():
    from app.models.catalog import EMOTIONS as VALENCE
    from app.seed import CHECKIN_EMOTIONS

    for kind, options in CHECKIN_EMOTIONS.items():
        for option in options:
            assert 1 <= len(option) <= 3 and all(k in VALENCE for k, _ in option)
            total = sum(VALENCE[k] * i for k, i in option) / sum(i for _, i in option)
            if kind in ("school", "sleep"):
                assert total < 0, (kind, option)
            if kind == "good":
                assert total > 0, (kind, option)


def test_every_checkin_has_emotions(session, demo):
    from app.repositories import moods

    checkins = moods.list_moods(session, demo.id, limit=1000)
    assert len(checkins) >= 25
    assert all(1 <= len(c.emotions) <= 3 for c in checkins)
    # low check-ins carry unpleasant emotions, high ones pleasant
    for c in checkins:
        valence = sum(EMOTIONS[e.emotion.key] for e in c.emotions)
        if c.mood <= 2:
            assert valence < 0, (c.mood, [e.emotion.key for e in c.emotions])
        if c.mood >= 4:
            assert valence > 0, (c.mood, [e.emotion.key for e in c.emotions])
    # the emotion filter finds them, midweek stress shows up
    assert moods.list_moods(session, demo.id, emotion="stress", limit=1000)
    assert moods.list_moods(session, demo.id, emotion="joy", limit=1000)


def test_seed_is_idempotent_and_can_reset(session, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", DEMO_PASSWORD)
    assert run_seed(session) == {
        "emotions_added": len(EMOTIONS), "demo_created": True, "generated_password": None,
        "demo_skipped": False}
    first = session.scalar(sa.select(User).where(User.email == DEMO_EMAIL))
    first_id = first.id
    entries = session.scalar(sa.select(sa.func.count()).select_from(JournalEntry))

    assert run_seed(session) == {
        "emotions_added": 0, "demo_created": False, "generated_password": None,
        "demo_skipped": False}
    assert session.scalar(sa.select(sa.func.count()).select_from(JournalEntry)) == entries

    assert run_seed(session, reset_demo=True)["demo_created"] is True
    again = session.scalar(sa.select(User).where(User.email == DEMO_EMAIL))
    assert again.id != first_id
    assert session.scalar(sa.select(sa.func.count()).select_from(User)) == 1
    assert session.scalar(sa.select(sa.func.count()).select_from(JournalEntry)) == entries


def test_demo_user_is_complete(session, demo):
    from werkzeug.security import check_password_hash

    assert check_password_hash(demo.password_hash, DEMO_PASSWORD)
    data = account.export_user_data(session, demo.id)
    assert data["privacy"]["ai_consent"] is True
    assert len(data["journal"]) >= 34 and len(data["daily_factors"]) == DAYS
    assert len(data["moods"]) >= 25
    assert {e["locale"] for e in data["journal"]} == {"bg"}  # the demo is in one language
    assert all(e["analysis"] for e in data["journal"])
    assert any(e["user_emotions"] for e in data["journal"])
    assert data["goals"] and data["conversations"] and data["custom_emotions"]


def test_demo_data_shows_the_patterns(session, demo):
    start, end = period()
    tz = demo.timezone

    # school is the most common trigger and goes with low mood
    triggers = stats.trigger_mood(session, demo.id, start, end)
    assert triggers[0]["key"] == "school" and triggers[0]["avg_mood"] < -0.5

    # midweek is clearly worse than the weekend
    weekdays = stats.weekday_averages(session, demo.id, start, end, tz)
    midweek = sum(w["avg_mood"] for w in weekdays[1:4]) / 3
    weekend = sum(w["avg_mood"] for w in weekdays[5:]) / 2
    assert midweek < -0.5 and weekend > 1.0

    # more and better sleep goes with better days, more stress with worse ones
    today = datetime.now(UTC).date()
    correlation = {
        c["factor"]: c["r"]
        for c in stats.factor_mood_correlation(
            session, demo.id, today - timedelta(days=DAYS), today + timedelta(days=1), tz
        )
    }
    assert correlation["sleep_hours"] > 0.6 and correlation["sleep_quality"] > 0.6
    assert correlation["stress_level"] < -0.6

    assert len(stats.weekly_trend(session, demo.id, start, end, tz)) >= 6
    assert sum(stats.distribution(session, demo.id, start, end).values()) > 60


def test_demo_shows_experiments_streak_and_test_weeks(session, demo):
    from app.repositories import corrections, experiments, insights, moods, school

    tz = demo.timezone
    assert moods.checkin_streak(session, demo.id, tz) == 12
    assert any(c.source == "quick" for c in moods.list_moods(session, demo.id, limit=1000))

    by_status = {x.status: x for x in experiments.list_experiments(session, demo.id)}
    assert set(by_status) == {"done", "active"}
    finished = experiments.experiment_result(session, demo.id, by_status["done"].id, tz)
    assert finished["target_result"]["enough_data"] and finished["target_result"]["difference"] > 0
    running = experiments.experiment_result(session, demo.id, by_status["active"].id, tz)
    assert not running["target_result"]["enough_data"]

    bundle = insights.insights_bundle(session, demo.id, tz)
    assert bundle["sleep"]["enough_data"] and bundle["sleep"]["difference"] > 0
    assert bundle["stress"]["difference"] < 0
    before = bundle["before_tests"]
    assert before["enough_data"] and before["mood_difference"] < 0 < before["stress_difference"]
    assert bundle["low_day_triggers"]["triggers"][0]["key"] == "school"

    today = datetime.now(UTC).date()
    events = school.events_between(session, demo.id, today - timedelta(days=60),
                                   today + timedelta(days=30))
    assert {e.kind for e in events} >= {"test", "exam", "deadline"}
    assert corrections.correction_hints(session, demo.id)


def test_jury_accounts(session, monkeypatch, tmp_path):
    from werkzeug.security import check_password_hash

    from app.repositories import experiments, moods
    from app.seed import JURY_DOMAIN, jury_email, seed_jury, write_jury_file

    created = seed_jury(session, count=2)
    assert [e for e, _ in created] == [jury_email(1), jury_email(2)]
    passwords = dict(created)
    assert len(set(passwords.values())) == 2 and all(len(p) >= 20 for p in passwords.values())
    for email, password in created:
        user = session.scalar(sa.select(User).where(User.email == email))
        assert email.endswith("@" + JURY_DOMAIN)
        assert check_password_hash(user.password_hash, password)
        # same sample data as the demo user
        assert moods.checkin_streak(session, user.id, user.timezone) == 12
        assert len(experiments.list_experiments(session, user.id)) == 2
        assert account.export_user_data(session, user.id)["privacy"]["ai_consent"] is True

    # again: existing accounts are kept, only missing ones are made
    assert [e for e, _ in seed_jury(session, count=3)] == [jury_email(3)]
    # reset: new passwords for all
    rebuilt = dict(seed_jury(session, count=2, reset=True))
    assert set(rebuilt) == {jury_email(1), jury_email(2)}
    assert rebuilt[jury_email(1)] != passwords[jury_email(1)]
    assert session.scalar(sa.select(sa.func.count()).select_from(User)) == 3

    path = write_jury_file(created, tmp_path / "jury.txt")
    write_jury_file([(jury_email(1), "new-one")], path)
    text = path.read_text(encoding="utf-8")
    assert "new-one" in text and passwords[jury_email(2)] in text
    assert passwords[jury_email(1)] not in text


def test_jury_command_works_in_production(app, monkeypatch, tmp_path):
    import app.seed as seed_module

    monkeypatch.setattr(seed_module, "JURY_FILE", tmp_path / "jury-accounts.txt")
    monkeypatch.delenv("ELIX_ENABLE_DEMO", raising=False)
    with app.app_context():
        db.create_all()
    app.config["PRODUCTION"] = True
    runner = app.test_cli_runner()
    try:
        out = runner.invoke(args=["seed", "--jury"]).output
        assert "jury1@elix.example" in out and "demo user skipped" in out
        assert (tmp_path / "jury-accounts.txt").read_text(encoding="utf-8").count("@elix.example") == 3
        assert "already exist" in runner.invoke(args=["seed", "--jury"]).output
    finally:
        with app.app_context():
            db.session.remove()
            db.drop_all()


def test_activity_tags_follow_the_entry_language(session, demo):
    data = account.export_user_data(session, demo.id)
    tagged = [(e["locale"], t) for e in data["journal"] for t in e["activity_tags"]]
    assert tagged
    assert all(t == ("спорт" if locale == "bg" else "sport") for locale, t in tagged)
