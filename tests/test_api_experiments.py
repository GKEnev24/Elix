"""Experiments: suggestions, start, tick days, stop, result, page and reminders."""

from datetime import UTC, datetime, timedelta

from tests.test_api_stats import _local_day


def start(client, key="walk_after_school"):
    return client.post("/api/experiments", json={"suggestion": key})


def test_suggestions_store_nothing(signed_in, app):
    client, _ = signed_in
    items = client.get("/api/experiments/suggestions").get_json()["items"]
    assert 2 <= len(items) <= 3
    assert {"key", "title", "description", "why", "factor", "days"} <= set(items[0])
    overview = client.get("/api/experiments").get_json()
    assert overview["active"] == [] and overview["done"] == [] and overview["suggestions"]


def test_start_tick_and_stop(signed_in):
    client, _ = signed_in
    res = start(client)
    assert res.status_code == 201
    exp = res.get_json()
    assert exp["status"] == "active" and len(exp["days"]) == 7
    assert exp["days"][0]["date"] == _local_day(0).isoformat() and exp["days"][0]["future"] is False
    assert exp["days"][-1]["future"] is True
    assert exp["result"]["enough_data"] is False and exp["result"]["days_needed"] == 4

    today = _local_day(0).isoformat()
    ticked = client.put(f"/api/experiments/{exp['id']}/days/{today}", json={"done": True}).get_json()
    assert ticked["days"][0]["done"] is True
    undone = client.post(f"/api/experiments/{exp['id']}/days", json={"date": today, "done": False}).get_json()
    assert undone["days"][0]["done"] is False

    # no future days and no days outside the experiment
    future = _local_day(-2).isoformat()
    assert client.put(f"/api/experiments/{exp['id']}/days/{future}", json={"done": True}).status_code == 400
    before = _local_day(5).isoformat()
    assert client.put(f"/api/experiments/{exp['id']}/days/{before}", json={"done": True}).status_code == 400

    stopped = client.post(f"/api/experiments/{exp['id']}/stop").get_json()
    assert stopped["status"] == "stopped"
    overview = client.get("/api/experiments").get_json()
    assert overview["active"] == [] and overview["done"][0]["id"] == exp["id"]
    assert client.delete(f"/api/experiments/{exp['id']}").status_code == 200
    assert client.get(f"/api/experiments/{exp['id']}").status_code == 404


def test_validation_and_privacy(signed_in, other_client):
    client, _ = signed_in
    assert start(client, "eat_less_sugar").status_code == 400  # not in the checked list
    exp = start(client).get_json()
    for method, path in [
        ("get", f"/api/experiments/{exp['id']}"),
        ("post", f"/api/experiments/{exp['id']}/stop"),
        ("delete", f"/api/experiments/{exp['id']}"),
        ("put", f"/api/experiments/{exp['id']}/days/{_local_day(0).isoformat()}"),
    ]:
        assert getattr(other_client, method)(path, json={"done": True}).status_code == 404, path
    assert other_client.get("/api/experiments").get_json()["active"] == []


def test_result_with_enough_days(signed_in, app):
    """Ten days of an experiment in the past: the result is an association with group sizes."""
    from app.extensions import db
    from app.repositories import experiments as repo

    client, user = signed_in
    first = _local_day(9)
    with app.app_context():
        row = repo.create_experiment(
            db.session, user["id"], title="Walk after school", action_text="walk",
            start_date=first, end_date=_local_day(0), target="mood_score",
        )
        exp_id = str(row.id)
        db.session.commit()
    for i in range(10):
        day = first + timedelta(days=i)
        done = i % 2 == 0
        when = datetime(day.year, day.month, day.day, 10, tzinfo=UTC).isoformat().replace("+00:00", "Z")
        client.post("/api/checkin", json={"mood": 5 if done else 2, "occurred_at": when})
        client.put(f"/api/experiments/{exp_id}/days/{day.isoformat()}", json={"done": done})
    result = client.get(f"/api/experiments/{exp_id}/result").get_json()
    assert result["enough_data"] is True
    assert result["with"]["count"] == 5 and result["without"]["count"] == 5
    assert result["with"]["avg_mood"] == 5 and result["without"]["avg_mood"] == 2
    assert result["difference"] == 3
    text = result["text"].lower()
    assert "5" in text and "caus" not in text
    assert "mood_score" not in text  # the measure is named in words


def test_experiments_page(signed_in):
    from tests.test_api_render import page_data

    client, _ = signed_in
    start(client)
    for lang in ("bg", "en"):
        client.set_cookie("elix_lang", lang)
        res = client.get("/experiments?try=screens_off")
        assert res.status_code == 200
        data = page_data(res)["experiments"]
        assert len(data["active"]) == 1 and data["suggestions"]


def test_evening_reminder_for_an_unticked_experiment(signed_in, app):
    from app.extensions import db
    from app.models import User
    from app.services import reminders

    client, user = signed_in
    client.patch("/api/account/profile", json={"timezone": "UTC"})
    exp = start(client).get_json()
    late = datetime.now(UTC).replace(hour=20, minute=0)
    with app.app_context():
        person = db.session.get(User, __import__("uuid").UUID(user["id"]))
        made = {n.type: n.text for n in reminders.due_for_user(db.session, person, late)}
        db.session.commit()
    assert "experiment" in made and exp["title"] in made["experiment"]
    # ticked off: no reminder the next evening
    with app.app_context():
        person = db.session.get(User, __import__("uuid").UUID(user["id"]))
        assert "experiment" not in {n.type for n in reminders.due_for_user(db.session, person, late)}


def test_result_text_names_the_measure_in_words(signed_in, app):
    from app.extensions import db
    from app.repositories import experiments as repo

    client, user = signed_in
    with app.app_context():
        ids = {}
        for target in ("mood_score", "sleep_hours"):
            row = repo.create_experiment(
                db.session, user["id"], title=f"Trial {len(ids) + 1}", action_text="x",
                start_date=_local_day(9), end_date=_local_day(0), target=target,
            )
            ids[target] = str(row.id)
        db.session.commit()
    for lang, mood_word in (("bg", "настроение"), ("en", "mood")):
        client.set_cookie("elix_lang", lang)
        for target, exp_id in ids.items():
            text = client.get(f"/api/experiments/{exp_id}/result").get_json()["text"]
            assert target not in text, (lang, text)
