"""Nothing of one user is ever visible to, or changeable by, another."""

from tests.test_api_journal import FakeModel, consent


def _own_data(client):
    ids = {}
    ids["mood"] = client.post("/api/moods", json={"mood": 3, "emotions": [{"key": "calm", "intensity": 2}], "note": "secret note"}).get_json()["id"]
    ids["journal"] = client.post("/api/journal", json={"body": "my secret diary"}).get_json()["id"]
    ids["goal"] = client.post("/api/goals", json={"text": "secret goal"}).get_json()["id"]
    ids["emotion"] = client.post("/api/emotions", json={"name": "Secret", "valence": 0}).get_json()["id"]
    ids["conversation"] = client.post("/api/ai/chat", json={"message": "secret chat"}).get_json()["conversation_id"]
    return ids


def test_user_a_cannot_reach_user_b(signed_in, other_client, app):
    client, _ = signed_in
    app.extensions["elix_ai_client"] = FakeModel()
    consent(client)
    consent(other_client)
    ids = _own_data(client)

    attempts = [
        ("get", f"/api/moods/{ids['mood']}"),
        ("patch", f"/api/moods/{ids['mood']}"),
        ("delete", f"/api/moods/{ids['mood']}"),
        ("get", f"/api/journal/{ids['journal']}"),
        ("patch", f"/api/journal/{ids['journal']}"),
        ("delete", f"/api/journal/{ids['journal']}"),
        ("post", f"/api/journal/{ids['journal']}/analyze"),
        ("post", f"/api/journal/{ids['journal']}/analysis/confirm"),
        ("get", f"/api/ai/compare?entry_id={ids['journal']}"),
        ("patch", f"/api/goals/{ids['goal']}"),
        ("delete", f"/api/goals/{ids['goal']}"),
        ("delete", f"/api/emotions/{ids['emotion']}"),
        ("get", f"/api/ai/conversations/{ids['conversation']}"),
        ("delete", f"/api/ai/conversations/{ids['conversation']}"),
    ]
    for method, path in attempts:
        res = getattr(other_client, method)(path, json={})
        assert res.status_code == 404, f"{method} {path} -> {res.status_code}"

    # lists, search, stats and the export of the other user contain none of it
    pages = [
        "/api/moods", "/api/journal", "/api/journal?q=secret", "/api/goals", "/api/emotions",
        "/api/ai/conversations", "/api/dashboard", "/api/moodmap?period=month",
        "/api/stats/overview?period=month", "/api/privacy/export",
    ]
    for path in pages:
        text = other_client.get(path).get_data(as_text=True)
        assert "secret" not in text.lower() and ids["mood"] not in text, path

    # and the owner still has everything
    assert client.get(f"/api/journal/{ids['journal']}").status_code == 200
    assert "secret note" in client.get("/api/privacy/export").get_data(as_text=True)


def test_api_answers_are_not_cached(signed_in):
    client, _ = signed_in
    res = client.get("/api/auth/me")
    assert res.headers["Cache-Control"] == "private, no-store"
    assert "Cookie" in res.headers["Vary"]
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in res.headers["Content-Security-Policy"]


def test_session_cookie_flags(client, api_db):
    from tests.conftest import register

    res = register(client)
    cookie = res.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_errors_never_leak_internals(signed_in):
    client, _ = signed_in
    res = client.post("/api/moods", data="{not json", content_type="application/json")
    assert res.status_code == 400 and res.get_json()["error"] == "invalid_json"
    assert "Traceback" not in res.get_data(as_text=True)
