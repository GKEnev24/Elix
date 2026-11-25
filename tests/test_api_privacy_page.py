"""The privacy page: what is stored, where the AI runs, and the app lock."""

from app import create_app
from app.config import TestConfig
from tests.conftest import PASSWORD


def test_summary_counts_what_is_stored(signed_in):
    client, _ = signed_in
    client.post("/api/checkin", json={"mood": 4})
    client.post("/api/journal", json={"body": "A note"})
    data = client.get("/api/privacy/summary").get_json()
    assert data["counts"]["moods"] == 1 and data["counts"]["journal"] == 1
    assert data["ai"]["local"] is True and data["ai"]["consent"] is False and data["ai"]["model"]
    assert data["app_lock"] == {"enabled": False, "relock_minutes": 5}
    assert data["export_url"] == "/api/privacy/export"


def test_privacy_page_renders_the_summary(signed_in):
    from tests.test_api_render import page_data

    client, _ = signed_in
    for lang in ("bg", "en"):
        client.set_cookie("elix_lang", lang)
        res = client.get("/privacy")
        assert res.status_code == 200
        assert page_data(res)["summary"] == client.get("/api/privacy/summary").get_json()


def test_counts_are_per_user(signed_in, other_client):
    client, _ = signed_in
    client.post("/api/checkin", json={"mood": 4})
    assert other_client.get("/api/privacy/summary").get_json()["counts"]["moods"] == 0


def test_app_lock_pin(signed_in, app):
    from app.extensions import db
    from app.models import User

    client, user = signed_in
    assert client.post("/api/privacy/pin", json={"pin": "1234", "password": "wrong-one"}).status_code == 403
    assert client.post("/api/privacy/pin", json={"pin": "12", "password": PASSWORD}).status_code == 400
    assert client.post("/api/privacy/pin", json={"pin": "12a4", "password": PASSWORD}).status_code == 400
    assert client.post("/api/privacy/pin", json={"pin": "2468", "password": PASSWORD}).status_code == 200
    assert client.get("/api/privacy/summary").get_json()["app_lock"]["enabled"] is True
    with app.app_context():
        stored = db.session.get(User, __import__("uuid").UUID(user["id"])).pin_hash
    assert stored and "2468" not in stored  # only a hash

    assert client.post("/api/privacy/unlock", json={"pin": "1111"}).get_json()["error"] == "wrong_pin"
    assert client.post("/api/privacy/unlock", json={"pin": "2468"}).status_code == 200
    # the lock is a screen lock: the session and the API keep working
    assert client.get("/api/auth/me").get_json()["user"]

    assert client.delete("/api/privacy/pin", json={"password": "wrong-one"}).status_code == 403
    assert client.delete("/api/privacy/pin", json={"password": PASSWORD}).status_code == 200
    assert client.get("/api/privacy/summary").get_json()["app_lock"]["enabled"] is False


class _Limited(TestConfig):
    RATELIMIT_ENABLED = True


def test_pin_guessing_is_limited():
    from app.extensions import db
    from tests.conftest import register

    app = create_app(_Limited)
    with app.app_context():
        db.create_all()
    try:
        client = app.test_client()
        register(client)
        client.post("/api/privacy/pin", json={"pin": "2468", "password": PASSWORD})
        codes = [client.post("/api/privacy/unlock", json={"pin": "0000"}).status_code for _ in range(6)]
        assert codes[:5] == [403] * 5 and codes[5] == 429
    finally:
        with app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()


def test_summary_needs_sign_in(client, api_db):
    assert client.get("/api/privacy/summary").status_code == 401
    assert client.post("/api/privacy/unlock", json={"pin": "1234"}).status_code == 401


def test_summary_links_the_model_terms(signed_in):
    client, _ = signed_in
    ai = client.get("/api/privacy/summary").get_json()["ai"]
    assert ai["terms_url"] == "https://gemma.ai/resources/terms"
    assert ai["prohibited_use_url"] == "https://gemma.ai/resources/prohibited-use"
