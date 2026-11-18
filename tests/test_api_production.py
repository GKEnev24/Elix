"""Running where other devices (or the internet) can reach the server."""

import logging
import threading

import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.security import UnsafeConfig
from app.services import accounts, ai_bridge
from tests.conftest import PASSWORD, register

STRONG_SECRET = "x" * 48


class Production(TestConfig):
    PRODUCTION = True
    SECRET_KEY = STRONG_SECRET


_made: list = []


def make(config):
    """An app of its own with fresh tables; they are dropped again after the test."""
    app = create_app(config)
    with app.app_context():
        db.create_all()
    _made.append(app)
    return app


@pytest.fixture(autouse=True)
def drop_made_tables():
    """On a shared PostgreSQL test database, tables left behind would break the next test."""
    yield
    while _made:
        app = _made.pop()
        with app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()


# ---------------------------------------------------------- start-up checks


@pytest.mark.parametrize("secret", ["", "change-me", "dev-only-change-me", "short-secret"])
def test_production_refuses_weak_secret(secret):
    config = type("Weak", (Production,), {"SECRET_KEY": secret})
    with pytest.raises(UnsafeConfig):
        create_app(config)


def test_production_turns_off_debug_and_secures_cookies():
    config = type("Debugging", (Production,), {"DEBUG": True})
    app = create_app(config)
    assert app.debug is False
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["REMEMBER_COOKIE_SECURE"] is True


def test_insecure_cookies_need_an_explicit_opt_in(caplog):
    config = type("Lan", (Production,), {"ALLOW_INSECURE_COOKIES": True})
    with caplog.at_level(logging.WARNING):
        app = create_app(config)
    assert app.config["SESSION_COOKIE_SECURE"] is False
    assert "ELIX_ALLOW_INSECURE_COOKIES" in caplog.text
    # and it is never on by default
    assert TestConfig.ALLOW_INSECURE_COOKIES is False


def test_development_listens_only_on_this_computer():
    from app.config import Config

    if not Config.PRODUCTION:
        assert Config.HOST == "127.0.0.1"


def test_errors_show_no_stack_trace():
    app = make(Production)

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internals")

    @app.get("/api/boom")
    def api_boom():
        raise RuntimeError("secret internals")

    client = app.test_client()
    page = client.get("/boom")
    assert page.status_code == 500 and "secret internals" not in page.get_data(as_text=True)
    api = client.get("/api/boom")
    assert api.status_code == 500 and api.get_json()["error"] == "server_error"
    assert "secret internals" not in api.get_data(as_text=True)
    assert "Strict-Transport-Security" in page.headers


# ----------------------------------------------------------- reverse proxy


def test_proxy_headers_are_ignored_without_trusted_proxies(client, api_db):
    res = client.get("/api/health", headers={"X-Forwarded-For": "6.6.6.6", "X-Forwarded-Proto": "https"})
    assert res.status_code == 200
    assert client.application.wsgi_app.__class__.__name__ != "ProxyFix"


def test_proxy_fix_sets_client_ip_scheme_and_host():
    config = type("Behind", (TestConfig,), {"TRUSTED_PROXIES": 1})
    app = create_app(config)
    seen = {}

    @app.get("/api/whoami")
    def whoami():
        from flask import request

        seen.update(ip=request.remote_addr, scheme=request.scheme, host=request.host)
        return {}

    app.test_client().get(
        "/api/whoami",
        headers={"X-Forwarded-For": "203.0.113.7", "X-Forwarded-Proto": "https", "X-Forwarded-Host": "elix.example.com"},
    )
    assert seen == {"ip": "203.0.113.7", "scheme": "https", "host": "elix.example.com"}


def test_allowed_hosts():
    config = type("Hosts", (TestConfig,), {"ALLOWED_HOSTS": ["elix.example.com"]})
    client = create_app(config).test_client()
    assert client.get("/api/health", headers={"Host": "elix.example.com"}).status_code == 200
    assert client.get("/api/health", headers={"Host": "evil.example.org"}).status_code == 400


def test_reset_link_uses_public_url(caplog):
    config = type("Public", (TestConfig,), {"PUBLIC_URL": "https://elix.example.com"})
    app = make(config)
    client = app.test_client()
    register(client)
    with caplog.at_level(logging.WARNING):
        client.post("/api/auth/forgot-password", json={"email": "ana@example.test"})
    assert "https://elix.example.com/reset-password/" in caplog.text


# ------------------------------------------------------------ abuse limits


class Limited(TestConfig):
    RATELIMIT_ENABLED = True
    AI_RATE_LIMIT = "2 per minute"


def test_failed_logins_lock_the_email(client, api_db):
    register(client)
    client.post("/api/auth/logout")
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "ana@example.test", "password": "wrong-pass"}).status_code == 401
    # locked now, even with the right password, and an unknown email behaves the same
    locked = client.post("/api/auth/login", json={"email": "ana@example.test", "password": PASSWORD})
    assert locked.status_code == 429 and locked.get_json()["error"] == "account_locked"
    assert 0 < locked.get_json()["retry_after"] <= 15 * 60
    assert locked.headers["Retry-After"] == str(locked.get_json()["retry_after"])
    for _ in range(5):
        client.post("/api/auth/login", json={"email": "nobody@example.test", "password": "wrong-pass"})
    assert client.post("/api/auth/login", json={"email": "nobody@example.test", "password": "x" * 9}).status_code == 429
    # another email is not affected
    accounts.clear_failures("ana@example.test")
    assert client.post("/api/auth/login", json={"email": "ana@example.test", "password": PASSWORD}).status_code == 200


def test_ai_routes_are_limited_per_user():
    from tests.test_api_journal import FakeModel

    app = make(Limited)
    app.extensions["elix_ai_client"] = FakeModel()
    with app.app_context():
        from app.repositories import emotions

        emotions.ensure_builtin_emotions(db.session)
        db.session.commit()
    client = app.test_client()
    register(client)
    client.patch("/api/privacy", json={"ai_consent": True})
    codes = [client.post("/api/ai/analyze", json={"text": "test"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    # the limit is per user: someone else can still use it
    other = app.test_client()
    register(other, email="boris@example.test", name="Boris")
    other.patch("/api/privacy", json={"ai_consent": True})
    assert other.post("/api/ai/analyze", json={"text": "test"}).status_code == 200


def test_register_and_reset_are_limited():
    app = make(Limited)
    client = app.test_client()
    codes = [client.post("/api/auth/forgot-password", json={"email": "a@example.test"}).status_code for _ in range(4)]
    assert codes == [202, 202, 202, 429]  # 3 per hour for one email


def test_ai_concurrency_cap(app):
    config = type("OneSlot", (TestConfig,), {"AI_MAX_CONCURRENT": 1, "AI_QUEUE_WAIT_SECONDS": 0.1})
    app = create_app(config)
    with app.app_context():
        held = threading.Event()
        release = threading.Event()

        def hold():
            with app.app_context(), ai_bridge.ai_slot():
                held.set()
                release.wait(5)

        worker = threading.Thread(target=hold)
        worker.start()
        held.wait(5)
        with pytest.raises(ai_bridge.AIBusy):
            with ai_bridge.ai_slot():
                pass
        release.set()
        worker.join()
        with ai_bridge.ai_slot():  # free again
            pass


def test_body_size_limit(client, api_db):
    res = client.post("/api/auth/login", data="x" * (2 * 1024 * 1024), content_type="application/json")
    assert res.status_code == 413
    assert "error" in res.get_json()


# -------------------------------------------------------------- demo user


def _seed_demo(app, monkeypatch):
    from app.seed import run_seed

    monkeypatch.setenv("DEMO_PASSWORD", "demo-test-password-123")
    with app.app_context():
        run_seed(db.session)
        db.session.commit()


def test_demo_cannot_sign_in_on_production(monkeypatch):
    from app.seed import DEMO_EMAIL

    app = make(Production)
    _seed_demo(app, monkeypatch)
    res = app.test_client().post("/api/auth/login", json={"email": DEMO_EMAIL, "password": "demo-test-password-123"})
    assert res.status_code == 401

    enabled = make(type("Demo", (Production,), {"ENABLE_DEMO": True}))
    _seed_demo(enabled, monkeypatch)
    res = enabled.test_client().post("/api/auth/login", json={"email": DEMO_EMAIL, "password": "demo-test-password-123"})
    assert res.status_code == 200
