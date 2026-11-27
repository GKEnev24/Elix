def add_mood(client, mood=4, emotions=(("calm", 3),), **extra):
    payload = {"mood": mood, "emotions": [{"key": k, "intensity": i} for k, i in emotions], **extra}
    return client.post("/api/moods", json=payload)


def test_create_and_list(signed_in):
    client, _ = signed_in
    res = add_mood(client, 2, [("stress", 4), ("tiredness", 2)], note="Long day")
    assert res.status_code == 201
    entry = res.get_json()
    assert entry["mood"] == 2
    assert entry["emotions"][0] == {"key": "stress", "intensity": 4}
    assert entry["mood_score"] < 0
    assert entry["occurred_at"].endswith("Z")

    add_mood(client, 5, [("joy", 5)])
    items = client.get("/api/moods").get_json()["items"]
    assert len(items) == 2
    stress_only = client.get("/api/moods?emotion=stress").get_json()["items"]
    assert [i["mood"] for i in stress_only] == [2]


def test_pagination(signed_in):
    client, _ = signed_in
    for _ in range(3):
        add_mood(client)
    first = client.get("/api/moods?limit=2").get_json()
    assert len(first["items"]) == 2 and first["next_cursor"]
    second = client.get(f"/api/moods?limit=2&cursor={first['next_cursor']}").get_json()
    assert len(second["items"]) == 1 and second["next_cursor"] is None


def test_update_and_delete(signed_in):
    client, _ = signed_in
    entry = add_mood(client, 3, note="ok").get_json()
    res = client.patch(f"/api/moods/{entry['id']}", json={"mood": 4, "note": None})
    assert res.get_json()["mood"] == 4 and res.get_json()["note"] is None
    assert client.delete(f"/api/moods/{entry['id']}").status_code == 200
    assert client.get(f"/api/moods/{entry['id']}").status_code == 404


def test_other_users_cannot_see_or_change(signed_in, other_client):
    client, _ = signed_in
    entry = add_mood(client).get_json()
    assert other_client.get(f"/api/moods/{entry['id']}").status_code == 404
    assert other_client.patch(f"/api/moods/{entry['id']}", json={"mood": 1}).status_code == 404
    assert other_client.delete(f"/api/moods/{entry['id']}").status_code == 404
    assert other_client.get("/api/moods").get_json()["items"] == []


def test_validation(signed_in):
    client, _ = signed_in
    assert add_mood(client, 6).status_code == 400
    assert add_mood(client, 3, [("boredom", 3)]).status_code == 400
    assert add_mood(client, 3, []).status_code == 400
    assert client.get("/api/moods/not-a-uuid").status_code == 404


def test_calendar(signed_in):
    client, _ = signed_in
    add_mood(client, 2, [("stress", 4)], occurred_at="2026-11-10T10:00:00Z")
    add_mood(client, 4, [("calm", 3)], occurred_at="2026-11-10T15:00:00Z")
    res = client.get("/api/moods/calendar?month=2026-11").get_json()
    assert res["month"] == "2026-11"
    assert res["days"] == [
        {"date": "2026-11-10", "count": 2, "avg_mood": 3.0, "top_emotion": "stress", "emotions": ["stress", "calm"]}
    ]
    assert client.get("/api/moods/calendar?month=2026-13").status_code == 400


def test_custom_emotions(signed_in, other_client):
    client, _ = signed_in
    res = client.post("/api/emotions", json={"name": "Homesick", "valence": -1})
    assert res.status_code == 201
    custom = res.get_json()
    assert custom["key"].startswith("custom:") and custom["is_builtin"] is False

    keys = [e["key"] for e in client.get("/api/emotions").get_json()["items"]]
    assert "joy" in keys and custom["key"] in keys
    assert add_mood(client, 2, [(custom["key"], 3)]).status_code == 201

    # another user can neither see nor use it
    assert custom["key"] not in [e["key"] for e in other_client.get("/api/emotions").get_json()["items"]]
    assert add_mood(other_client, 2, [(custom["key"], 3)]).status_code == 400
    assert other_client.delete(f"/api/emotions/{custom['id']}").status_code == 404

    # the same name in other letter case or spacing is a duplicate
    assert client.post("/api/emotions", json={"name": "  homesick ", "valence": 0}).status_code == 409
    assert client.post("/api/emotions", json={"name": "Носталгия", "valence": 0}).status_code == 201
    assert client.post("/api/emotions", json={"name": "носталгия", "valence": 0}).status_code == 409
    # another user may use the same name
    assert other_client.post("/api/emotions", json={"name": "Homesick", "valence": -1}).status_code == 201

    assert client.delete(f"/api/emotions/{custom['id']}").status_code == 200


def test_crisis_note_is_flagged(signed_in):
    client, _ = signed_in
    res = add_mood(client, 1, [("sadness", 5)], note="I want to kill myself")
    assert res.get_json()["crisis"] is True
