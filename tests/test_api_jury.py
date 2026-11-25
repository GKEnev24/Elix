"""Jury test accounts sign in through the real login route on a production server."""

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.seed import DEMO_EMAIL, jury_email, run_seed, seed_jury


class Production(TestConfig):
    PRODUCTION = True
    SECRET_KEY = "j" * 48


def make_app():
    app = create_app(Production)
    with app.app_context():
        db.create_all()
    return app


def drop(app):
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def test_every_jury_account_signs_in_on_production(monkeypatch):
    from app.services import accounts as accounts_service

    accounts_service._failures.clear()
    monkeypatch.setenv("DEMO_PASSWORD", "demo-for-this-test-1")
    app = make_app()
    try:
        with app.app_context():
            run_seed(db.session, with_demo=True)
            accounts = seed_jury(db.session, 3)
            db.session.commit()
        assert [email for email, _ in accounts] == [jury_email(n) for n in (1, 2, 3)]
        assert len({password for _, password in accounts}) == 3  # random, all different

        for email, password in accounts:
            client = app.test_client()
            res = client.post("/api/auth/login", json={"email": email, "password": password})
            assert res.status_code == 200, (email, res.get_json())
            assert res.get_json()["user"]["email"] == email
            # a working account: pages and data, with sample entries to look at
            assert client.get("/dashboard").status_code == 200
            assert client.get("/api/journal").get_json()["items"], email
            assert client.get("/mood-map").status_code == 200
            # secure cookie on a production server
            assert "Secure" in res.headers.get("Set-Cookie", "")

        # the seeded demo account stays blocked on production
        blocked = app.test_client().post("/api/auth/login", json={"email": DEMO_EMAIL, "password": "demo-for-this-test-1"})
        assert blocked.status_code == 401
    finally:
        drop(app)


def test_wrong_password_for_a_jury_account_is_refused():
    app = make_app()
    try:
        with app.app_context():
            run_seed(db.session)
            seed_jury(db.session, 1)
            db.session.commit()
        res = app.test_client().post("/api/auth/login", json={"email": jury_email(1), "password": "not-the-password"})
        assert res.status_code == 401
    finally:
        drop(app)


def test_jury_accounts_are_separate_from_each_other():
    app = make_app()
    try:
        with app.app_context():
            run_seed(db.session)
            accounts = seed_jury(db.session, 2)
            db.session.commit()
        first, second = app.test_client(), app.test_client()
        first.post("/api/auth/login", json={"email": accounts[0][0], "password": accounts[0][1]})
        second.post("/api/auth/login", json={"email": accounts[1][0], "password": accounts[1][1]})
        entry = first.post("/api/journal", json={"body": "only for jury one"}).get_json()
        assert second.get(f"/api/journal/{entry['id']}").status_code == 404
    finally:
        drop(app)
