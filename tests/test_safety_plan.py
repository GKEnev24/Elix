"""The personal safety plan: saved per user, private, exported and deleted with the rest."""

from tests.conftest import PASSWORD


def test_an_empty_plan_then_saving_parts(signed_in):
    client, _ = signed_in
    empty = client.get("/api/safety-plan").get_json()
    assert empty["coping"] == [] and empty["contacts"] == [] and empty["updated_at"] is None

    res = client.put("/api/safety-plan", json={"coping": ["Breathe for 1 minute", "  A walk  "]})
    assert res.status_code == 200 and res.get_json()["coping"] == ["Breathe for 1 minute", "A walk"]
    res = client.put("/api/safety-plan", json={"contacts": [{"name": "Mum", "phone": "+359 888 123"}]})
    data = res.get_json()
    assert data["contacts"] == [{"name": "Mum", "phone": "+359 888 123"}]
    assert data["coping"] == ["Breathe for 1 minute", "A walk"]  # parts not sent stay


def test_bad_input_is_refused(signed_in):
    client, _ = signed_in
    assert client.put("/api/safety-plan", json={"coping": ["x" * 121]}).status_code == 400
    assert client.put("/api/safety-plan", json={"coping": ["a"] * 11}).status_code == 400
    assert client.put("/api/safety-plan", json={"contacts": [{"name": "Mum", "phone": "call me"}]}).status_code == 400
    assert client.put("/api/safety-plan", json={"other": []}).status_code == 400


def test_nobody_else_sees_it(signed_in, other_client):
    client, _ = signed_in
    client.put("/api/safety-plan", json={"reasons": ["My-private-reason"]})
    assert other_client.get("/api/safety-plan").get_json()["reasons"] == []
    assert "My-private-reason" not in other_client.get("/safety-plan").get_data(as_text=True)


def test_page_export_and_wipe(signed_in):
    client, _ = signed_in
    client.put("/api/safety-plan", json={"warning_signs": ["Sleepless nights"], "safe_words": ["beats me at chess"]})
    assert "Sleepless nights" in client.get("/safety-plan").get_data(as_text=True)
    exported = client.get("/api/privacy/export").get_json()
    assert exported["safety_plan"][0]["warning_signs"] == ["Sleepless nights"]
    assert exported["safety_plan"][0]["safe_words"] == ["beats me at chess"]
    assert client.delete("/api/privacy/data", json={"password": PASSWORD}).status_code == 200
    assert client.get("/api/safety-plan").get_json()["warning_signs"] == []


def test_a_visitor_gets_nothing(client):
    assert client.get("/api/safety-plan").status_code == 401


# ---------- safe and warning phrases for the crisis check ----------

from app.ai import crisis  # noqa: E402
from tests.fake_ai import FakeModel, consent  # noqa: E402


def test_safe_and_warning_phrases_in_the_check():
    # without personal words: the built-in list only
    assert crisis.check_crisis("Брат ми ме бие на шах всеки ден")
    assert not crisis.check_crisis("I can't take it anymore")
    with crisis.personal_words(safe=["ме бие на шах"], warning=["I can't take it anymore"]):
        assert not crisis.check_crisis("Брат ми МЕ БИЕ НА ШАХ всеки ден")
        assert crisis.check_crisis("Honestly i can’t take it anymore.")
        # a safe phrase only hides itself, never another crisis phrase in the same text
        assert crisis.check_crisis("Ме бие на шах, а и не искам да живея")
    # the words belong to one block (one request), not to everyone after it
    assert crisis.check_crisis("Брат ми ме бие на шах всеки ден")


def test_a_safe_phrase_must_be_more_than_a_crisis_phrase():
    assert crisis.safe_phrase_problem("ме бие") == "only_crisis_phrase"
    assert crisis.safe_phrase_problem("  Want to die!  ") == "only_crisis_phrase"
    assert crisis.safe_phrase_problem("ме бие на шах") is None
    assert crisis.safe_phrase_problem("умирам от смях") is None


def test_phrases_are_saved_and_checked(signed_in):
    client, _ = signed_in
    res = client.put("/api/safety-plan", json={"safe_words": ["ме бие на шах"], "warning_words": ["не издържам повече"]})
    assert res.status_code == 200
    assert res.get_json()["safe_words"] == ["ме бие на шах"]
    assert res.get_json()["warning_words"] == ["не издържам повече"]

    refused = client.put("/api/safety-plan", json={"safe_words": ["ме бие"]})
    assert refused.status_code == 400 and refused.get_json()["error"] == "safe_word_too_short"
    assert client.put("/api/safety-plan", json={"warning_words": ["аа"]}).status_code == 400
    assert client.get("/api/safety-plan").get_json()["safe_words"] == ["ме бие на шах"]

    def note(text):
        return client.post("/api/moods", json={"mood": 3, "emotions": [{"key": "calm", "intensity": 2}], "note": text}).get_json()

    assert note("Тате пак ме бие на шах")["crisis"] is False
    assert note("Днес просто не издържам повече")["crisis"] is True
    assert note("Ме бие на шах, но и ме бие вкъщи")["crisis"] is True


def test_phrases_are_per_user(signed_in, other_client):
    client, _ = signed_in
    client.put("/api/safety-plan", json={"safe_words": ["ме бие на шах"]})
    payload = {"mood": 3, "emotions": [{"key": "calm", "intensity": 2}], "note": "Ме бие на шах"}
    assert client.post("/api/moods", json=payload).get_json()["crisis"] is False
    assert other_client.post("/api/moods", json=payload).get_json()["crisis"] is True


class CrisisModel(FakeModel):
    """A model that marks every chat message as a crisis and confirms it when asked."""

    def chat_json(self, messages, schema):
        props = schema.get("properties", {})
        if "reply" in props:
            self.calls += 1
            return {"reply": "ok", "crisis": True}
        if "category" in props:
            return {"category": "self_harm", "evidence": "scared"}
        return super().chat_json(messages, schema)


def test_the_chat_respects_both_lists(signed_in, app):
    client, _ = signed_in
    consent(client)
    app.extensions["elix_ai_client"] = CrisisModel()
    client.put("/api/safety-plan", json={"safe_words": ["dying of laughter"], "warning_words": ["nobody would notice"]})

    assert client.post("/api/ai/chat", json={"message": "dying of laughter"}).get_json()["crisis"] is False
    assert client.post("/api/ai/chat", json={"message": "nobody would notice if I left"}).get_json()["crisis"] is True
    # other words next to the safe phrase still go to the model's check
    assert client.post("/api/ai/chat", json={"message": "dying of laughter but also scared of tonight"}).get_json()["crisis"] is True
