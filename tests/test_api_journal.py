import pytest

from app.ai import ModelUnavailable


class FakeModel:
    """Answers like the model would, chosen by the JSON schema it is asked for."""

    def __init__(self, fail=False):
        self.fail = fail
        self.calls = 0

    def chat_json(self, messages, schema):
        self.calls += 1
        if self.fail:
            raise ModelUnavailable("down")
        props = schema.get("properties", {})
        if "emotions" in props:
            return {
                "emotions": [{"key": "stress", "intensity": 4}, {"key": "disappointment", "intensity": 3}],
                "triggers": ["school"],
                "stress_factors": ["maths test"],
                "topics": ["grades"],
                "reflection": "That sounds like a heavy day.",
                "suggestions": [
                    {"type": "breathing", "text": "Breathe slowly for a minute."},
                    {"type": "study_break", "text": "Take a short walk."},
                ],
                "crisis": False,
            }
        if "reply" in props:
            return {"reply": "Thank you for telling me. What helped last time?", "crisis": False}
        if "items" in props:
            return {
                "items": [
                    {"type": "breathing", "text": "Try one minute of slow breathing."},
                    {"type": "study_break", "text": "Study 25 minutes, then rest 5."},
                    {"type": "goal", "text": "Go to bed before 23:00 today."},
                ]
            }
        if "category" in props:
            return {"category": "none"}
        return {"text": "Stress came up a few times, mostly around school."}

    def chat_text(self, messages):
        return "ok"


@pytest.fixture()
def model(app):
    fake = FakeModel()
    app.extensions["elix_ai_client"] = fake
    return fake


def consent(client, value=True):
    assert client.patch("/api/privacy", json={"ai_consent": value}).status_code == 200


def write(client, text="We had a maths test today and I think I failed.", **extra):
    return client.post("/api/journal", json={"body": text, **extra})


def test_without_consent_nothing_goes_to_the_model(signed_in, model):
    client, _ = signed_in
    res = write(client)
    assert res.status_code == 201
    assert res.get_json()["ai_status"] == "none" and res.get_json()["analysis"] is None
    assert model.calls == 0
    entry_id = res.get_json()["id"]
    for method, path in [
        ("post", f"/api/journal/{entry_id}/analyze"),
        ("post", "/api/ai/analyze"),
        ("get", "/api/ai/summary"),
        ("get", "/api/ai/recommendations"),
        ("post", "/api/ai/chat"),
    ]:
        res = getattr(client, method)(path, json={"text": "hi", "message": "hi"})
        assert res.status_code == 403, path
        assert res.get_json()["error"] == "ai_consent_required"
    assert model.calls == 0


def test_entry_is_analysed_with_consent(signed_in, model):
    client, _ = signed_in
    consent(client)
    res = write(client, title="Maths", activity_tags=["school"])
    entry = res.get_json()
    assert entry["ai_status"] == "ok"
    analysis = entry["analysis"]
    assert analysis["emotions"][0] == {"key": "stress", "intensity": 4}
    assert analysis["triggers"] == ["school"]
    assert analysis["mood_score"] < 0
    assert analysis["confirmed"] is False
    assert entry["activity_tags"] == ["school"]


def test_failed_analysis_keeps_the_entry_and_can_be_retried(signed_in, model):
    client, _ = signed_in
    consent(client)
    model.fail = True
    entry = write(client).get_json()
    assert entry["ai_status"] == "failed" and entry["analysis"] is None
    assert client.post(f"/api/journal/{entry['id']}/analyze").status_code == 503
    model.fail = False
    retry = client.post(f"/api/journal/{entry['id']}/analyze")
    assert retry.status_code == 200 and retry.get_json()["ai_status"] == "ok"


def test_confirm_and_correct(signed_in, model):
    client, _ = signed_in
    consent(client)
    entry = write(client).get_json()
    url = f"/api/journal/{entry['id']}/analysis/confirm"
    accepted = client.post(url, json={}).get_json()["analysis"]
    assert accepted["confirmed"] is True
    corrected = client.post(url, json={"emotions": [{"key": "tiredness", "intensity": 2}]}).get_json()["analysis"]
    assert corrected["emotions"] == [{"key": "tiredness", "intensity": 2}]
    assert corrected["ai_emotions"][0]["key"] == "stress"


def test_list_search_and_filters(signed_in, model):
    client, _ = signed_in
    write(client, "Football with friends was great", activity_tags=["sport"], occurred_at="2026-11-01T12:00:00Z")
    write(client, "Long day at school", occurred_at="2026-11-10T12:00:00Z")
    assert len(client.get("/api/journal").get_json()["items"]) == 2
    assert [i["excerpt"] for i in client.get("/api/journal?q=football").get_json()["items"]] == [
        "Football with friends was great"
    ]
    assert len(client.get("/api/journal?activity=sport").get_json()["items"]) == 1
    assert len(client.get("/api/journal?from=2026-11-05").get_json()["items"]) == 1
    page = client.get("/api/journal?limit=1").get_json()
    assert page["next_cursor"]
    rest = client.get(f"/api/journal?limit=1&cursor={page['next_cursor']}").get_json()
    assert len(rest["items"]) == 1 and rest["items"][0]["id"] != page["items"][0]["id"]


def test_edit_reanalyses_and_delete(signed_in, model):
    client, _ = signed_in
    consent(client)
    entry = write(client).get_json()
    before = model.calls
    res = client.patch(f"/api/journal/{entry['id']}", json={"title": "New title"})
    assert res.get_json()["title"] == "New title" and model.calls == before
    client.patch(f"/api/journal/{entry['id']}", json={"body": "Different text now."})
    assert model.calls == before + 1
    assert client.delete(f"/api/journal/{entry['id']}").status_code == 200
    assert client.get(f"/api/journal/{entry['id']}").status_code == 404


def test_journal_is_private(signed_in, other_client, model):
    client, _ = signed_in
    entry = write(client).get_json()
    for method in ("get", "patch", "delete"):
        res = getattr(other_client, method)(f"/api/journal/{entry['id']}", json={"title": "x"})
        assert res.status_code == 404
    assert other_client.get("/api/journal").get_json()["items"] == []
    assert other_client.get("/api/journal?q=maths").get_json()["items"] == []


def test_crisis_entry_shows_no_tips(signed_in, model):
    client, _ = signed_in
    consent(client)
    entry = write(client, "I don't want to live anymore").get_json()
    assert entry["analysis"]["crisis"] is True
    assert entry["analysis"]["suggestions"] == []


def test_ai_routes(signed_in, model):
    client, _ = signed_in
    consent(client)
    first = write(client, "Tired after school.", occurred_at="2026-11-15T12:00:00Z").get_json()
    second = write(client).get_json()

    analysis = client.post("/api/ai/analyze", json={"text": "Exam tomorrow"}).get_json()["analysis"]
    assert analysis["emotions"]
    assert len(client.get("/api/journal").get_json()["items"]) == 2  # nothing saved

    compare = client.get(f"/api/ai/compare?entry_id={second['id']}").get_json()
    assert compare["previous_count"] == 1 and compare["text"]
    assert client.get(f"/api/ai/compare?entry_id={first['id']}").status_code == 200

    summary = client.get("/api/ai/summary?period=week").get_json()
    assert summary["entry_count"] >= 1 and summary["text"]

    recs = client.get("/api/ai/recommendations").get_json()
    assert {r["type"] for r in recs["items"]} >= {"goal"}
    again = client.get("/api/ai/recommendations").get_json()
    assert [r["id"] for r in again["items"]] == [r["id"] for r in recs["items"]]  # saved ones


def test_chat_and_conversations(signed_in, other_client, model):
    client, _ = signed_in
    consent(client)
    first = client.post("/api/ai/chat", json={"message": "I am nervous about the exam"}).get_json()
    assert first["reply"]["role"] == "assistant" and first["crisis"] is False
    conv = first["conversation_id"]
    client.post("/api/ai/chat", json={"conversation_id": conv, "message": "Thanks"})

    detail = client.get(f"/api/ai/conversations/{conv}").get_json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert client.get("/api/ai/conversations").get_json()["items"][0]["message_count"] == 4

    consent(other_client)
    assert other_client.get(f"/api/ai/conversations/{conv}").status_code == 404
    assert other_client.post("/api/ai/chat", json={"conversation_id": conv, "message": "hi"}).status_code == 404

    crisis = client.post("/api/ai/chat", json={"message": "I want to kill myself"}).get_json()
    assert crisis["crisis"] is True
    assert client.delete(f"/api/ai/conversations/{conv}").status_code == 200


def test_goals(signed_in, other_client):
    client, _ = signed_in
    goal = client.post("/api/goals", json={"text": "Sleep 8 hours", "due_date": "2026-11-20"}).get_json()
    assert goal["status"] == "active"
    done = client.patch(f"/api/goals/{goal['id']}", json={"status": "done"}).get_json()
    assert done["status"] == "done"
    assert [g["id"] for g in client.get("/api/goals?status=done").get_json()["items"]] == [goal["id"]]
    assert other_client.patch(f"/api/goals/{goal['id']}", json={"status": "done"}).status_code == 404
    assert client.delete(f"/api/goals/{goal['id']}").status_code == 200


def test_corrections_are_remembered_and_used_as_hints(signed_in, model, app):
    from app.extensions import db
    from app.repositories import corrections

    client, user = signed_in
    consent(client)
    entry = write(client).get_json()
    url = f"/api/journal/{entry['id']}/analysis/confirm"
    client.post(url, json={})  # accepting changes nothing to learn from
    # the user swaps stress for tiredness and keeps disappointment: one replacement
    client.post(url, json={"emotions": [{"key": "tiredness", "intensity": 3}, {"key": "disappointment", "intensity": 3}]})
    with app.app_context():
        hints = corrections.correction_hints(db.session, user["id"])
    assert hints[0]["ai_key"] == "stress" and hints[0]["user_key"] == "tiredness"
    assert hints[0]["word"] == "maths test"  # the entry's stress factor goes with it

    # the next analysis receives the user's hints and today's exam period
    seen = {}
    import app.ai as ai_module

    original = ai_module.analyze_entry

    def spy(*args, **kwargs):
        seen.update(corrections=kwargs.get("corrections"), exam_period=kwargs.get("exam_period"))
        return original(*args, **kwargs)

    ai_module.analyze_entry = spy
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo

        today = datetime.now(ZoneInfo("Europe/Sofia")).date().isoformat()
        client.put(f"/api/activities?date={today}", json={"exam_period": "exam"})
        write(client, "Another hard day.")
    finally:
        ai_module.analyze_entry = original
    assert seen["exam_period"] is True
    assert seen["corrections"] and seen["corrections"][0]["user_key"] == "tiredness"


def test_compare_uses_fixed_wording_unless_asked(signed_in, model):
    client, _ = signed_in
    consent(client)
    write(client, "Tired after school.", occurred_at="2026-11-15T12:00:00Z")
    entry = write(client).get_json()
    before = model.calls
    plain = client.get(f"/api/ai/compare?entry_id={entry['id']}").get_json()
    assert model.calls == before, "the default comparison must not ask the model"
    assert plain["text"] and plain["text_source"] == "template" and plain["previous_count"] == 1
    worded = client.get(f"/api/ai/compare?entry_id={entry['id']}&wording=model").get_json()
    assert model.calls == before + 1 and worded["text_source"] == "model"
    assert worded["previous_count"] == plain["previous_count"]  # the numbers come from code either way
