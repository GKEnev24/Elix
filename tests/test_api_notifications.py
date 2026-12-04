from datetime import UTC, datetime

from app.extensions import db
from app.models import User
from app.services import reminders


def test_settings(signed_in):
    client, _ = signed_in
    settings = client.get("/api/notifications/settings").get_json()
    assert settings["enabled"] is True and settings["checkin_time"] == "19:00:00"
    res = client.patch("/api/notifications/settings", json={"checkin_time": "08:30", "journal_enabled": True})
    assert res.get_json()["checkin_time"] == "08:30:00" and res.get_json()["journal_enabled"] is True
    assert client.patch("/api/notifications/settings", json={"checkin_time": "25:00"}).status_code == 400


def _user(app, email="ana@example.test"):
    with app.app_context():
        return db.session.scalar(db.select(User).where(User.email == email))


def test_due_reminders_once_per_day(signed_in, app):
    client, _ = signed_in
    client.patch("/api/account/profile", json={"timezone": "UTC"})
    client.patch("/api/notifications/settings", json={"checkin_time": "00:00", "journal_enabled": True, "journal_time": "00:00"})

    first = client.get("/api/notifications/due").get_json()["items"]
    assert "checkin" in {n["type"] for n in first}
    assert "journal" not in {n["type"] for n in first}  # the journal was removed
    again = client.get("/api/notifications/due").get_json()["items"]
    assert [n for n in again if n["type"] == "checkin"] == []

    listed = client.get("/api/notifications").get_json()
    assert listed["unread"] >= 1
    one = listed["items"][0]["id"]
    assert client.post(f"/api/notifications/{one}/read").get_json()["read_at"]
    client.post("/api/notifications/read-all")
    assert client.get("/api/notifications").get_json()["unread"] == 0


def test_no_checkin_reminder_after_a_checkin(signed_in, app):
    client, _ = signed_in
    client.patch("/api/account/profile", json={"timezone": "UTC"})
    client.patch("/api/notifications/settings", json={"checkin_time": "00:00"})
    client.post("/api/moods", json={"mood": 4, "emotions": [{"key": "calm", "intensity": 3}]})
    types = {n["type"] for n in client.get("/api/notifications/due").get_json()["items"]}
    assert "checkin" not in types


def test_master_switch_and_scheduler_job(signed_in, app, other_client):
    client, _ = signed_in
    client.patch("/api/notifications/settings", json={"enabled": False})
    assert client.get("/api/notifications/due").get_json()["items"] == []

    # the background job reaches the other user, whose reminders are on
    with app.app_context():
        boris = db.session.scalar(db.select(User).where(User.email == "boris@example.test"))
        boris.timezone = "UTC"
        db.session.commit()
    late = datetime.now(UTC).replace(hour=23, minute=0)
    with app.app_context():
        boris = db.session.scalar(db.select(User).where(User.email == "boris@example.test"))
        made = {n.type for n in reminders.due_for_user(db.session, boris, late)}
        db.session.commit()
    assert "checkin" in made
    assert other_client.get("/api/notifications").get_json()["unread"] >= 1
    assert client.get("/api/notifications").get_json()["unread"] == 0


def test_other_users_notifications_are_hidden(signed_in, other_client):
    client, _ = signed_in
    client.patch("/api/account/profile", json={"timezone": "UTC"})
    client.patch("/api/notifications/settings", json={"checkin_time": "00:00"})
    item = client.get("/api/notifications/due").get_json()["items"][0]
    assert other_client.post(f"/api/notifications/{item['id']}/read").status_code == 404
