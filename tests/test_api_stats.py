from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from tests.test_api_journal import FakeModel, consent

# a new user's days are counted in this zone; tests must use the same calendar
USER_TZ = ZoneInfo("Europe/Sofia")


def _local_day(days: int):
    return datetime.now(USER_TZ).date() - timedelta(days=days)


def iso_days_ago(days: int, hour: int = 12) -> str:
    """Midday of a local day, as UTC; safe at any time the tests run."""
    moment = datetime.combine(_local_day(days), time(hour), tzinfo=USER_TZ).astimezone(UTC)
    return moment.isoformat().replace("+00:00", "Z")


def day_ago(days: int) -> str:
    return _local_day(days).isoformat()


def fill(client, days=8):
    """A check-in per day: low mood and stress on poorly slept days, calm on the others."""
    for d in range(days):
        tired = d % 2 == 0
        client.post("/api/moods", json={
            "mood": 2 if tired else 4,
            "emotions": [{"key": "stress" if tired else "calm", "intensity": 4 if tired else 3}],
            "occurred_at": iso_days_ago(d),
        })
        client.put(f"/api/activities?date={day_ago(d)}", json={
            "sleep_quality": 2 if tired else 5, "sleep_hours": 5 if tired else 8.5,
            "events": ["test"] if tired else [],
        })


def test_activities_put_get_range(signed_in, other_client):
    client, _ = signed_in
    today = day_ago(0)
    empty = client.get(f"/api/activities?date={today}").get_json()
    assert empty["exists"] is False

    res = client.put(f"/api/activities?date={today}", json={"sleep_quality": 4, "sleep_hours": 7.5, "events": ["match"]})
    assert res.status_code == 200 and res.get_json()["sleep_hours"] == 7.5
    # PUT replaces the day
    res = client.put(f"/api/activities?date={today}", json={"stress_level": 3})
    assert res.get_json()["sleep_quality"] is None and res.get_json()["stress_level"] == 3

    assert client.put(f"/api/activities?date={today}", json={"sleep_quality": 9}).status_code == 400
    future = _local_day(-3).isoformat()
    assert client.put(f"/api/activities?date={future}", json={}).status_code == 400

    items = client.get(f"/api/activities/range?from={day_ago(7)}&to={today}").get_json()["items"]
    assert len(items) == 1
    assert other_client.get(f"/api/activities?date={today}").get_json()["exists"] is False


def test_stats_endpoints(signed_in):
    client, _ = signed_in
    fill(client)
    overview = client.get("/api/stats/overview?period=week").get_json()
    assert overview["checkin_count"] == 7
    assert overview["top_emotions"][0]["key"] in {"stress", "calm"}
    assert len(overview["by_weekday"]) == 7
    assert overview["streak_days"] >= 7

    dist = client.get("/api/stats/distribution?period=month").get_json()
    assert dist["moods"]["2"] == 4 and dist["moods"]["4"] == 4

    trend = client.get("/api/stats/trend?period=week").get_json()
    assert len(trend["points"]) == 7
    weekly = client.get("/api/stats/trend?period=month&bucket=week").get_json()
    assert weekly["bucket"] == "week" and weekly["points"]

    compare = client.get("/api/stats/compare-weeks").get_json()
    assert set(compare) == {"current", "previous", "mood_delta"}

    corr = {c["factor"]: c for c in client.get("/api/stats/correlations?period=month").get_json()["items"]}
    assert corr["sleep_quality"]["r"] > 0.9
    assert corr["sleep_quality"]["strength"] == "strong" and corr["sleep_quality"]["direction"] == "positive"

    assert client.get("/api/stats/overview?period=year").status_code == 400


def test_dashboard(signed_in):
    client, user = signed_in
    empty = client.get("/api/dashboard").get_json()
    assert empty["today"]["done"] is False and empty["recent_entries"] == []
    assert empty["display_name"] == user["display_name"]
    assert empty["motivation"]
    assert len(empty["trend"]) == 14

    client.post("/api/moods", json={"mood": 4, "emotions": [{"key": "joy", "intensity": 4}]})
    client.post("/api/journal", json={"body": "Nice day with friends"})
    full = client.get("/api/dashboard").get_json()
    assert full["today"]["done"] is True
    assert full["current_mood"][0]["key"] == "joy"
    assert len(full["recent_entries"]) == 1
    assert full["week"]["checkin_count"] == 1


def test_mood_map(signed_in, app, other_client):
    client, _ = signed_in
    fill(client)
    data = client.get("/api/moodmap?period=week").get_json()
    keys = {s["key"] for s in data["wheel"]}
    assert keys == {"stress", "calm"}
    assert abs(sum(s["share"] for s in data["wheel"]) - 1) < 0.01
    assert len(data["trend"]) == 7 and len(data["by_weekday"]) == 7
    links = {(link["factor"], link["emotion"], link["note"]) for link in data["activity_links"]}
    assert ("sleep_quality", "stress", "less_often") in links

    stress = client.get("/api/moodmap/emotion/stress").get_json()
    assert stress["count"] == 4 and all(i["kind"] == "mood" for i in stress["items"])
    assert client.get("/api/moodmap/emotion/boredom").status_code == 404
    assert other_client.get("/api/moodmap/emotion/stress").get_json()["count"] == 0


def test_pdf_report(signed_in, app):
    client, _ = signed_in
    app.extensions["elix_ai_client"] = FakeModel()
    consent(client)
    fill(client)
    client.post("/api/journal", json={"body": "Maths test, I am worried."})
    for lang in ("bg", "en"):
        client.set_cookie("elix_lang", lang)
        res = client.get("/api/reports/progress.pdf?period=month")
        assert res.status_code == 200
        assert res.mimetype == "application/pdf"
        assert res.data.startswith(b"%PDF")
    assert client.get("/api/reports/progress.pdf?period=year").status_code == 400


def test_stats_need_login(client, api_db):
    for path in ["/api/dashboard", "/api/stats/overview", "/api/moodmap", "/api/reports/progress.pdf", "/api/activities"]:
        assert client.get(path).status_code == 401, path


def test_exam_period_in_daily_factors(signed_in):
    client, _ = signed_in
    today = day_ago(0)
    assert client.get(f"/api/activities?date={today}").get_json()["exam_period"] == "none"
    res = client.put(f"/api/activities?date={today}", json={"sleep_hours": 6, "exam_period": "exam"})
    assert res.status_code == 200 and res.get_json()["exam_period"] == "exam"
    assert client.get(f"/api/activities?date={today}").get_json()["exam_period"] == "exam"
    assert client.put(f"/api/activities?date={today}", json={"exam_period": "holiday"}).status_code == 400
    # PUT replaces the day: left out means "none"
    assert client.put(f"/api/activities?date={today}", json={"sleep_hours": 7}).get_json()["exam_period"] == "none"
