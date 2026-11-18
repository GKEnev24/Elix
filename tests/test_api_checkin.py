"""One-tap check-in and the streak."""


def test_one_tap_checkin(signed_in):
    client, _ = signed_in
    res = client.post("/api/checkin", json={"mood": 4})
    assert res.status_code == 201
    body = res.get_json()
    assert body["entry"]["mood"] == 4 and body["entry"]["emotions"] == []
    assert body["streak_days"] == 1 and body["today_count"] == 1

    again = client.post("/api/checkin", json={"mood": 2, "emotions": [{"key": "stress", "intensity": 3}], "note": "test tomorrow"}).get_json()
    assert again["today_count"] == 2 and again["streak_days"] == 1
    assert again["entry"]["emotions"] == [{"key": "stress", "intensity": 3}]
    # it is an ordinary check-in
    assert len(client.get("/api/moods").get_json()["items"]) == 2


def test_checkin_limits(signed_in):
    client, _ = signed_in
    four = [{"key": k, "intensity": 2} for k in ("joy", "calm", "pride", "gratitude")]
    assert client.post("/api/checkin", json={"mood": 3, "emotions": four}).status_code == 400
    assert client.post("/api/checkin", json={"mood": 0}).status_code == 400
    assert client.post("/api/checkin", json={"mood": 3, "emotions": [{"key": "aliens", "intensity": 2}]}).status_code == 400
    assert client.post("/api/checkin", json={"mood": 3, "note": "x" * 501}).status_code == 400


def test_checkin_flags_a_crisis_note(signed_in):
    client, _ = signed_in
    res = client.post("/api/checkin", json={"mood": 1, "note": "I want to kill myself"}).get_json()
    assert res["entry"]["crisis"] is True


def test_streak_on_the_dashboard(signed_in):
    client, _ = signed_in
    assert client.get("/api/dashboard").get_json()["streak_days"] == 0
    client.post("/api/checkin", json={"mood": 3})
    assert client.get("/api/dashboard").get_json()["streak_days"] == 1


def test_checkin_needs_sign_in_and_is_private(client, api_db, other_client):
    assert client.post("/api/checkin", json={"mood": 3}).status_code == 401
    other_client.post("/api/checkin", json={"mood": 5})
    from tests.conftest import register

    register(client)
    assert client.get("/api/dashboard").get_json()["streak_days"] == 0
