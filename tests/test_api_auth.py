import re

import pytest

from app import create_app
from app.config import TestConfig
from tests.conftest import PASSWORD, register


def test_register_signs_in_and_creates_settings(client, api_db):
    res = register(client, email="Ana@Example.test", language="en")
    assert res.status_code == 201
    user = res.get_json()["user"]
    assert user["email"] == "ana@example.test"
    assert user["language"] == "en"
    assert user["ai_consent"] is False
    assert client.get("/api/auth/me").get_json()["user"]["display_name"] == "Ana"
    privacy = client.get("/api/privacy").get_json()
    assert privacy["ai_consent"] is False and privacy["profile_visibility"] == "private"


def test_register_rejects_bad_input_and_duplicates(client, api_db):
    res = register(client, password="short")
    assert res.status_code == 400
    body = res.get_json()
    assert body["error"] == "invalid_input" and "password" in body["fields"]
    assert register(client).status_code == 201
    assert register(client).get_json()["error"] == "email_taken"


def test_login_logout(client, api_db):
    register(client)
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").get_json() == {"user": None}

    wrong = client.post("/api/auth/login", json={"email": "ana@example.test", "password": "nope-nope"})
    unknown = client.post("/api/auth/login", json={"email": "x@example.test", "password": PASSWORD})
    # the same answer, so the response does not tell whether the email exists
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json() == unknown.get_json()

    ok = client.post("/api/auth/login", json={"email": "ANA@example.test", "password": PASSWORD})
    assert ok.status_code == 200
    assert client.get("/api/account/profile").status_code == 200


def test_messages_follow_the_language_cookie(client, api_db):
    client.set_cookie("elix_lang", "bg")
    res = client.post("/api/auth/login", json={"email": "x@example.test", "password": "whatever1"})
    assert res.get_json()["message"] == "Имейлът или паролата не са верни."


def test_private_routes_need_login(client, api_db):
    for method, path in [
        ("get", "/api/account/profile"),
        ("patch", "/api/account/profile"),
        ("get", "/api/privacy"),
        ("get", "/api/privacy/export"),
        ("delete", "/api/account"),
    ]:
        res = getattr(client, method)(path, json={})
        assert res.status_code == 401, path
        assert res.get_json()["error"] == "login_required"


def test_password_reset_flow(client, api_db, caplog):
    register(client)
    client.post("/api/auth/logout")

    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.test"})
    known = client.post("/api/auth/forgot-password", json={"email": "ana@example.test"})
    assert unknown.status_code == known.status_code == 202
    assert unknown.get_json() == known.get_json()

    link = re.search(r"/reset-password/(\S+)", caplog.text)
    assert link, "the link is printed when no MAIL_SERVER is set"
    token = link.group(1)

    assert client.post("/api/auth/reset-password", json={"token": "x" * 20, "password": "new-pass-123"}).status_code == 400
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "new-pass-123"}).status_code == 200
    # a link works once
    again = client.post("/api/auth/reset-password", json={"token": token, "password": "other-pass-123"})
    assert again.get_json()["error"] == "invalid_token"

    assert client.post("/api/auth/login", json={"email": "ana@example.test", "password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "ana@example.test", "password": "new-pass-123"}).status_code == 200


def test_profile_update(signed_in):
    client, _ = signed_in
    res = client.patch("/api/account/profile", json={"display_name": "Ani", "timezone": "Europe/London", "avatar_color": "#7cc6a4"})
    assert res.status_code == 200
    assert res.get_json()["display_name"] == "Ani"
    assert res.get_json()["timezone"] == "Europe/London"
    assert client.patch("/api/account/profile", json={"timezone": "Mars/Base"}).get_json()["error"] == "invalid_timezone"
    assert client.patch("/api/account/profile", json={"email": "x@example.test"}).status_code == 400
    # the age groups the settings page sends, "" meaning not set
    for value in ("under_13", "13-14", "15-18", "19+"):
        assert client.patch("/api/account/profile", json={"age_group": value}).get_json()["age_group"] == value
    assert client.patch("/api/account/profile", json={"age_group": ""}).get_json()["age_group"] is None


DEMO_TEST_PASSWORD = "demo-test-password-123"


def test_demo_user_from_the_seed_can_sign_in(client, api_db, app, monkeypatch):
    from app.extensions import db
    from app.seed import DEMO_EMAIL, run_seed

    monkeypatch.setenv("DEMO_PASSWORD", DEMO_TEST_PASSWORD)
    with app.app_context():
        run_seed(db.session)
        db.session.commit()
    res = client.post("/api/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_TEST_PASSWORD})
    assert res.status_code == 200, res.get_json()
    assert client.get("/api/dashboard").status_code == 200
    assert client.get("/api/stats/overview?period=month").get_json()["top_triggers"][0]["key"] == "school"


def test_change_password(signed_in):
    client, _ = signed_in
    bad = client.post("/api/account/change-password", json={"current_password": "wrong-one", "new_password": "new-pass-123"})
    assert bad.status_code == 403
    ok = client.post("/api/account/change-password", json={"current_password": PASSWORD, "new_password": "new-pass-123"})
    assert ok.status_code == 200
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"email": "ana@example.test", "password": "new-pass-123"}).status_code == 200


def test_privacy_consent_and_export(signed_in):
    client, _ = signed_in
    res = client.patch("/api/privacy", json={"ai_consent": True})
    assert res.get_json()["ai_consent"] is True
    assert res.get_json()["consent_at"].endswith("Z")
    assert client.get("/api/auth/me").get_json()["user"]["ai_consent"] is True

    export = client.get("/api/privacy/export")
    assert export.status_code == 200
    assert "attachment" in export.headers["Content-Disposition"]
    data = export.get_json()
    assert data["profile"]["email"] == "ana@example.test"
    assert "password_hash" not in str(data)


def test_delete_account_needs_password(signed_in):
    client, _ = signed_in
    assert client.delete("/api/account", json={"password": "wrong-one"}).status_code == 403
    assert client.delete("/api/account", json={"password": PASSWORD}).status_code == 200
    assert client.get("/api/auth/me").get_json() == {"user": None}
    assert client.post("/api/auth/login", json={"email": "ana@example.test", "password": PASSWORD}).status_code == 401


def test_delete_data_keeps_account(signed_in):
    client, _ = signed_in
    assert client.delete("/api/privacy/data", json={"password": PASSWORD}).status_code == 200
    assert client.get("/api/account/profile").status_code == 200


class _LimitedConfig(TestConfig):
    RATELIMIT_ENABLED = True


def test_login_is_rate_limited():
    from app.extensions import db
    from app.services import accounts

    accounts._failures.clear()
    app = create_app(_LimitedConfig)
    client = app.test_client()
    with app.app_context():
        db.create_all()
        try:
            codes = [
                client.post("/api/auth/login", json={"email": "x@example.test", "password": "whatever1"}).status_code
                for _ in range(6)
            ]
        finally:
            # a shared PostgreSQL test database must not keep these tables
            db.session.remove()
            db.drop_all()
            db.engine.dispose()
    assert codes[:5] == [401] * 5
    assert codes[5] == 429


class _CsrfConfig(TestConfig):
    WTF_CSRF_ENABLED = True


def test_csrf_is_required_for_changes():
    client = create_app(_CsrfConfig).test_client()
    res = register(client)
    assert res.status_code == 400
    assert res.get_json()["error"] == "csrf_failed"
