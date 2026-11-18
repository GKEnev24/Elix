"""Tests, exams and deadlines on the calendar, and the exam countdown."""

from datetime import timedelta

from tests.test_api_stats import _local_day


def add(client, days_ahead, kind="test", title="Maths test"):
    return client.post("/api/school-events", json={"date": _local_day(-days_ahead).isoformat(), "kind": kind, "title": title})


def test_create_list_update_delete(signed_in):
    client, _ = signed_in
    res = add(client, 3)
    assert res.status_code == 201
    event = res.get_json()
    assert event["kind"] == "test" and event["title"] == "Maths test"

    month = _local_day(-3).strftime("%Y-%m")
    items = client.get(f"/api/school-events?month={month}").get_json()["items"]
    assert [i["id"] for i in items] == [event["id"]]

    start, end = _local_day(0).isoformat(), _local_day(-30).isoformat()
    assert len(client.get(f"/api/school-events?from={start}&to={end}").get_json()["items"]) == 1

    changed = client.patch(f"/api/school-events/{event['id']}", json={"kind": "exam", "note": "chapters 1-4"}).get_json()
    assert changed["kind"] == "exam" and changed["note"] == "chapters 1-4" and changed["title"] == "Maths test"
    assert client.delete(f"/api/school-events/{event['id']}").status_code == 200
    assert client.get(f"/api/school-events?month={month}").get_json()["items"] == []


def test_validation(signed_in):
    client, _ = signed_in
    assert add(client, 1, kind="party").status_code == 400
    assert add(client, 1, title="").status_code == 400
    assert client.get("/api/school-events?month=2026-13").status_code == 400
    assert client.get("/api/school-events?from=2026-01-01").status_code == 400


def test_events_are_private(signed_in, other_client):
    client, _ = signed_in
    event = add(client, 2).get_json()
    assert other_client.patch(f"/api/school-events/{event['id']}", json={"title": "x"}).status_code == 404
    assert other_client.delete(f"/api/school-events/{event['id']}").status_code == 404
    month = _local_day(-2).strftime("%Y-%m")
    assert other_client.get(f"/api/school-events?month={month}").get_json()["items"] == []


def test_exam_countdown_on_the_dashboard(signed_in):
    from tests.test_api_render import page_data

    client, _ = signed_in
    assert page_data(client.get("/dashboard"))["next_exam"] is None
    add(client, 20, kind="deadline", title="Essay")  # deadlines are not counted down
    add(client, 9, kind="exam", title="History exam")
    add(client, 25, kind="matura", title="Matura")
    nxt = page_data(client.get("/dashboard"))["next_exam"]
    assert nxt["title"] == "History exam" and nxt["days_left"] == 9 and nxt["kind"] == "exam"


def test_school_events_on_the_mood_page(signed_in):
    from tests.test_api_render import page_data

    client, _ = signed_in
    add(client, 0, title="Today's test")
    data = page_data(client.get("/mood"))
    assert [e["title"] for e in data["school_events"]["items"]] == ["Today's test"]
