"""What the assistant notes from a chat, and saving it as a mood check-in."""

import pytest

from tests.test_api_journal import FakeModel, consent


class LoggingModel(FakeModel):
    """Answers chat like the model would when it noted something from the story."""

    def __init__(self, log=None, **kw):
        super().__init__(**kw)
        self.log = log

    def chat_json(self, messages, schema):
        if "reply" in schema.get("properties", {}):
            self.calls += 1
            return {"reply": "That sounds like a long day. How did the evening go?", "crisis": False, "log": self.log}
        return super().chat_json(messages, schema)


GOOD_LOG = {
    "event": "Maths test after school",
    "people": ["Maria"],
    "emotions": [{"key": "stress", "intensity": 4}, {"key": "boredom", "intensity": 3}],
    "triggers": ["school", "aliens"],
    "energy": 2,
}


@pytest.fixture()
def chatting(signed_in, app):
    client, _ = signed_in
    consent(client)
    model = LoggingModel(log=GOOD_LOG)
    app.extensions["elix_ai_client"] = model
    return client, model


def test_chat_answer_carries_the_checked_log(chatting):
    client, _ = chatting
    res = client.post("/api/ai/chat", json={"message": "We had a maths test, I'm drained."})
    assert res.status_code == 200
    log = res.get_json()["log"]
    # unknown keys (boredom, aliens) never reach the API
    assert log == {
        "event": "Maths test after school",
        "people": ["Maria"],
        "emotions": [{"key": "stress", "intensity": 4}],
        "triggers": ["school"],
        "energy": 2,
    }


def test_no_log_when_nothing_was_noted(chatting):
    client, model = chatting
    model.log = None
    assert client.post("/api/ai/chat", json={"message": "hi"}).get_json()["log"] is None


def test_no_log_in_a_crisis(chatting):
    client, _ = chatting
    res = client.post("/api/ai/chat", json={"message": "I want to kill myself"}).get_json()
    assert res["crisis"] is True and res["log"] is None


def test_saving_a_log_makes_a_mood_check_in(chatting):
    client, _ = chatting
    log = client.post("/api/ai/chat", json={"message": "Maths test."}).get_json()["log"]
    res = client.post("/api/ai/chat/log", json=log)
    assert res.status_code == 201
    entry = res.get_json()
    assert entry["emotions"] == [{"key": "stress", "intensity": 4}]
    assert entry["mood"] == 1  # stress -2 -> 1 on the 1-5 scale
    assert entry["note"] == "Maths test after school (Maria)"
    # it counts like any check-in
    assert client.get("/api/moods").get_json()["items"][0]["id"] == entry["id"]
    assert client.get("/api/stats/overview?period=week").get_json()["checkin_count"] == 1


def test_saving_a_log_can_set_the_mood_or_use_the_energy(chatting):
    client, _ = chatting
    assert client.post("/api/ai/chat/log", json={**GOOD_LOG, "emotions": [{"key": "calm", "intensity": 3}], "triggers": ["school"], "mood": 4}).get_json()["mood"] == 4
    only_energy = client.post("/api/ai/chat/log", json={"event": "Quiet day", "energy": 3})
    assert only_energy.status_code == 201 and only_energy.get_json()["mood"] == 3


def test_saving_a_log_is_checked(chatting, other_client):
    client, _ = chatting
    assert client.post("/api/ai/chat/log", json={"event": "nothing"}).status_code == 400
    assert client.post("/api/ai/chat/log", json={"emotions": [{"key": "aliens", "intensity": 3}]}).status_code == 400
    assert client.post("/api/ai/chat/log", json={"emotions": [{"key": "joy", "intensity": 9}]}).status_code == 400
    assert client.post("/api/ai/chat/log", json={"triggers": ["aliens"], "energy": 3}).status_code == 400
    # another user's custom emotion cannot be used
    custom = other_client.post("/api/emotions", json={"name": "Mine", "valence": 0}).get_json()["key"]
    res = client.post("/api/ai/chat/log", json={"emotions": [{"key": custom, "intensity": 2}]})
    assert res.status_code == 400 and res.get_json()["error"] == "unknown_emotion"


def test_saving_a_log_needs_sign_in(client, api_db):
    assert client.post("/api/ai/chat/log", json={"energy": 3}).status_code == 401


def test_the_log_is_kept_with_the_conversation(chatting, other_client):
    client, model = chatting
    first = client.post("/api/ai/chat", json={"message": "Maths test, I'm drained."}).get_json()
    model.log = None
    client.post("/api/ai/chat", json={"conversation_id": first["conversation_id"], "message": "Thanks"})
    messages = client.get(f"/api/ai/conversations/{first['conversation_id']}").get_json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]
    assert messages[1]["log"] == first["log"] and messages[1]["log"]["emotions"][0]["key"] == "stress"
    assert messages[0]["log"] is None and messages[3]["log"] is None
    # the reply itself carries it too
    assert first["reply"]["log"] == first["log"]
    # it is part of the data download, and private
    export = client.get("/api/privacy/export").get_json()
    logs = [m["log"] for c in export["conversations"] for m in c["messages"] if m["log"]]
    assert logs and logs[0]["event"] == "Maths test after school"
    assert other_client.get(f"/api/ai/conversations/{first['conversation_id']}").status_code == 404
