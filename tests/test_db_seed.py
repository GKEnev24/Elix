from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa

from app.extensions import db
from app.models import JournalEntry, User
from app.models.catalog import EMOTIONS, SUGGESTION_TYPES, TRIGGERS
from app.repositories import account, stats
from app.seed import DAYS, DEMO_EMAIL, DEMO_PASSWORD, run_seed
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


@pytest.fixture()
def demo(session):
    run_seed(session)
    return session.scalar(sa.select(User).where(User.email == DEMO_EMAIL))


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


def test_seed_is_idempotent_and_can_reset(session):
    assert run_seed(session) == {"emotions_added": len(EMOTIONS), "demo_created": True}
    first = session.scalar(sa.select(User).where(User.email == DEMO_EMAIL))
    first_id = first.id
    entries = session.scalar(sa.select(sa.func.count()).select_from(JournalEntry))

    assert run_seed(session) == {"emotions_added": 0, "demo_created": False}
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
    assert {e["locale"] for e in data["journal"]} == {"bg", "en"}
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
