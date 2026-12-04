"""Nothing private reaches a page that should not have it.

A second user writes text with a unique marker; the signed-in user then opens
every page and the main JSON lists. The marker, the other user's email and any
secret (password hashes, reset tokens, the secret key) must never appear, and
pages with private data must not be kept by any cache.
"""

import pytest

PAGES = ["/dashboard", "/mood", "/analysis", "/stats", "/mood-map",
         "/activities", "/settings", "/experiments", "/privacy", "/assistant", "/safety-plan"]
API = ["/api/auth/me", "/api/dashboard", "/api/moods", "/api/moods/calendar",
       "/api/moodmap", "/api/stats/overview", "/api/notifications", "/api/privacy/export", "/api/safety-plan"]
MARKER = "OTHER-USERS-PRIVATE-7f3a"
SECRETS = ("password_hash", "pbkdf2:", "scrypt:", "token_hash", "reset_token", "SECRET_KEY", "DATABASE_URL")


@pytest.fixture()
def other_users_data(other_client):
    other_client.post("/api/moods", json={"mood": 2, "emotions": [{"key": "stress", "intensity": 3}], "note": MARKER})
    other_client.put("/api/safety-plan", json={"reasons": [MARKER]})
    other_client.post("/api/goals", json={"text": MARKER})
    return "boris@example.test"


@pytest.mark.parametrize("path", PAGES + API)
def test_nothing_of_another_user_and_no_secrets(signed_in, other_users_data, path):
    client, me = signed_in
    res = client.get(path)
    assert res.status_code == 200, path
    text = res.get_data(as_text=True)
    assert MARKER not in text and other_users_data not in text
    for secret in SECRETS:
        assert secret not in text, f"{secret} in {path}"


@pytest.mark.parametrize("path", PAGES + API)
def test_private_answers_are_never_cached(signed_in, path):
    client, _ = signed_in
    assert "no-store" in client.get(path).headers.get("Cache-Control", "")


def test_signed_in_pages_ask_search_engines_to_stay_away(signed_in):
    client, _ = signed_in
    assert 'name="robots" content="noindex, nofollow"' in client.get("/dashboard").get_data(as_text=True)


def test_a_visitor_gets_no_private_data(client, other_users_data):
    assert client.get("/api/auth/me").get_json() == {"user": None}  # by design: who is signed in, nobody
    for path in API[1:]:
        res = client.get(path)
        assert res.status_code == 401, path
        assert MARKER not in res.get_data(as_text=True)
