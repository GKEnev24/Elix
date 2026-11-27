"""Translation of the user's own text into the page language."""

import pytest

from app.ai import translate
from app.ai.ollama import ModelUnavailable


class FakeTranslator:
    """Answers each call with "<target>: <item>", and records the calls."""

    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def chat_json(self, messages, schema):
        import json

        items = json.loads(messages[-1]["content"])["items"]
        self.calls.append(items)
        if self.fail:
            raise ModelUnavailable("down")
        target = "EN" if "into English" in messages[0]["content"] else "BG"
        return {"translations": [f"{target}: {item}" for item in items]}

    def chat_text(self, messages):
        raise AssertionError("not used")


@pytest.fixture(autouse=True)
def empty_cache():
    translate.clear_cache()
    yield
    translate.clear_cache()


def test_language_is_told_by_the_letters():
    assert translate.language_of("Днес беше хубав ден") == "bg"
    assert translate.language_of("Today was a good day") == "en"
    assert translate.language_of("12:30 :)") is None


def test_only_text_in_the_other_language_reaches_the_model():
    model = FakeTranslator()
    out = translate.translate_texts(["Днес беше хубав ден", "Already English", "ок"], "en", client=model)
    assert out == ["EN: Днес беше хубав ден", "Already English", "ок"]
    assert model.calls == [["Днес беше хубав ден"]]


def test_both_directions():
    model = FakeTranslator()
    assert translate.translate_texts(["I won the match"], "bg", client=model) == ["BG: I won the match"]


def test_a_second_time_comes_from_the_cache():
    model = FakeTranslator()
    translate.translate_texts(["Днес беше хубав ден"], "en", client=model)
    translate.translate_texts(["Днес беше хубав ден"], "en", client=model)
    assert len(model.calls) == 1


def test_long_text_is_split_and_joined():
    model = FakeTranslator()
    sentence = "Това е едно доста дълго изречение за деня ми в училище. "
    text = (sentence * 40).strip()
    (out,) = translate.translate_texts([text], "en", client=model)
    assert len(model.calls) > 1 and all(sum(len(i) for i in call) <= translate.MAX_CHARS for call in model.calls)
    assert out.count("EN:") == sum(len(call) for call in model.calls)


def test_a_failure_is_raised_and_not_cached():
    with pytest.raises(ModelUnavailable):
        translate.translate_texts(["Днес беше хубав ден"], "en", client=FakeTranslator(fail=True))
    model = FakeTranslator()
    assert translate.translate_texts(["Днес беше хубав ден"], "en", client=model) == ["EN: Днес беше хубав ден"]


def test_route_needs_consent_and_translates(app, signed_in):
    client, _ = signed_in
    app.extensions["elix_ai_client"] = FakeTranslator()
    payload = {"items": ["Днес беше хубав ден", "fine"], "target": "en"}
    assert client.post("/api/ai/translate", json=payload).status_code == 403

    assert client.patch("/api/privacy", json={"ai_consent": True}).status_code == 200
    res = client.post("/api/ai/translate", json=payload)
    assert res.status_code == 200
    assert res.get_json()["items"] == ["EN: Днес беше хубав ден", "fine"]


def test_route_answers_503_when_the_model_is_down(app, signed_in):
    client, _ = signed_in
    app.extensions["elix_ai_client"] = FakeTranslator(fail=True)
    client.patch("/api/privacy", json={"ai_consent": True})
    res = client.post("/api/ai/translate", json={"items": ["Днес беше хубав ден"], "target": "en"})
    assert res.status_code == 503 and res.get_json()["error"] == "ai_unavailable"
