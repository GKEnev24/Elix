import pytest
import sqlalchemy as sa

from app import create_app
from app.config import TestConfig
from app.extensions import db

PASSWORD = "test-pass-123"


@pytest.fixture()
def app():
    from app.services import accounts

    # failed sign-ins are kept in memory by the server; every test starts clean
    accounts._failures.clear()
    return create_app(TestConfig)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def api_db(app):
    """Fresh tables for one API test, with the built-in emotions.

    No app context stays open while the test runs: each request gets its own,
    like in production, so nothing (such as the signed-in user) leaks between
    two clients.
    """
    from app.repositories import emotions

    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        db.create_all()
        emotions.ensure_builtin_emotions(db.session)
        db.session.commit()
    yield db
    with app.app_context():
        db.session.remove()
        db.drop_all()


def register(client, email="ana@example.test", name="Ana", password=PASSWORD, **extra):
    return client.post(
        "/api/auth/register",
        json={"email": email, "display_name": name, "password": password, **extra},
    )


@pytest.fixture()
def signed_in(client, api_db):
    """A client signed in as a new user; returns (client, user json)."""
    res = register(client)
    assert res.status_code == 201, res.get_json()
    return client, res.get_json()["user"]


@pytest.fixture()
def other_client(app, api_db):
    """A second browser, signed in as another user."""
    other = app.test_client()
    res = register(other, email="boris@example.test", name="Boris")
    assert res.status_code == 201
    return other
