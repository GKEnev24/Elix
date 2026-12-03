""""What would happen if…?": the practice simulator always answers, the model only with consent."""

import json

from app.ai.ollama import ModelUnavailable


class FakeModel:
    def __init__(self, answer=None, fail=False):
        self.answer = answer
        self.fail = fail
        self.calls = []

    def chat_json(self, messages, schema):
        self.calls.append(json.loads(messages[-1]["content"]))
        if self.fail:
            raise ModelUnavailable("down")
        return self.answer

    def chat_text(self, messages):
        raise AssertionError("not used")


GOOD = {"thought": "You want to protect yourself.", "emotions": ["anxiety", "made-up"],
        "consequences": "You may feel better now, worse later.", "healthier": "Take one small step."}


def ask(client, **body):
    return client.post("/api/ai/whatif", json={"scenario": "test", "locale": "en", **body})


def test_without_consent_the_prepared_answer_comes_back(app, signed_in):
    client, _ = signed_in
    app.extensions["elix_ai_client"] = model = FakeModel(GOOD)
    res = ask(client, option="quit")
    assert res.status_code == 200
    data = res.get_json()
    assert data["source"] == "prepared" and data["style"] == "unhelpful" and data["healthier"]
    assert model.calls == []  # the model never saw anything


def test_with_consent_the_local_model_writes_the_analysis(app, signed_in):
    client, _ = signed_in
    client.patch("/api/privacy", json={"ai_consent": True})
    app.extensions["elix_ai_client"] = model = FakeModel(GOOD)
    data = ask(client, option="friend").get_json()
    assert data["source"] == "ai" and data["style"] == "helpful"
    assert data["emotions"] == ["anxiety"]  # unknown keys are dropped
    assert model.calls[0]["reaction"].startswith("I text a friend")


def test_own_words_are_analysed_and_a_failure_falls_back(app, signed_in):
    client, _ = signed_in
    client.patch("/api/privacy", json={"ai_consent": True})
    app.extensions["elix_ai_client"] = FakeModel(fail=True)
    data = ask(client, own="I would just go to sleep early").get_json()
    assert data["source"] == "prepared" and data["style"] is None and data["thought"]


def test_crisis_words_get_help_and_never_reach_the_model(app, signed_in):
    client, _ = signed_in
    client.patch("/api/privacy", json={"ai_consent": True})
    app.extensions["elix_ai_client"] = model = FakeModel(GOOD)
    data = ask(client, own="I want to die").get_json()
    assert data["crisis"] is True and model.calls == []


def test_unknown_situations_and_empty_choices_are_refused(signed_in):
    client, _ = signed_in
    assert client.post("/api/ai/whatif", json={"scenario": "nope", "option": "x"}).status_code == 404
    assert ask(client).status_code == 400
    assert ask(client, own="   ").status_code == 400


def test_the_page_opens(signed_in):
    client, _ = signed_in
    assert client.get("/what-if").status_code == 200


def test_both_languages_have_the_same_situations_and_choices():
    from app.ai.whatif import scenarios
    from app.models.catalog import EMOTION_KEYS

    shape = lambda locale: [(s["key"], [o["key"] for o in s["options"]]) for s in scenarios(locale)]
    assert shape("bg") == shape("en") and len(shape("bg")) >= 8
    for locale in ("bg", "en"):
        for s in scenarios(locale):
            for o in s["options"]:
                assert o["style"] in {"helpful", "mixed", "unhelpful"}
                assert set(o["emotions"]) <= set(EMOTION_KEYS)
                assert all(o[k] for k in ("text", "thought", "consequences", "healthier"))


def test_a_new_situation_answers(signed_in):
    client, _ = signed_in
    data = client.post("/api/ai/whatif", json={"scenario": "peer", "option": "no", "locale": "bg"}).get_json()
    assert data["style"] == "helpful" and data["source"] == "prepared"
