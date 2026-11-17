from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterIn
from app.schemas.journal import JournalCreateIn, JournalListQuery
from app.schemas.moods import MoodCreateIn, MoodOut


def test_register_needs_a_long_enough_password():
    with pytest.raises(ValidationError):
        RegisterIn(email="a@example.com", display_name="A", password="short")
    ok = RegisterIn(email="a@example.com", display_name=" Ani ", password="long-enough")
    assert ok.display_name == "Ani"


def test_unknown_fields_are_refused():
    with pytest.raises(ValidationError):
        JournalCreateIn(body="text", is_admin=True)


def test_emotion_keys_are_checked():
    MoodCreateIn(mood=3, emotions=[{"key": "stress", "intensity": 4}])
    MoodCreateIn(mood=3, emotions=[{"key": "custom:12", "intensity": 1}])
    with pytest.raises(ValidationError):
        MoodCreateIn(mood=3, emotions=[{"key": "boredom", "intensity": 4}])
    with pytest.raises(ValidationError):
        MoodCreateIn(mood=3, emotions=[{"key": "stress", "intensity": 6}])


def test_dates_come_out_as_utc():
    out = MoodOut(
        id="00000000-0000-0000-0000-000000000001",
        mood=4,
        emotions=[{"key": "calm", "intensity": 3}],
        occurred_at=datetime(2026, 11, 17, 8, 30, tzinfo=timezone.utc),
        mood_score=1.0,
    )
    assert out.model_dump(mode="json")["occurred_at"] == "2026-11-17T08:30:00Z"


def test_list_query_reads_from_and_to():
    query = JournalListQuery.model_validate({"from": "2026-11-01", "to": "2026-11-17", "q": "test"})
    assert query.date_from.day == 1
    assert query.limit == 20
