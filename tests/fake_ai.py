"""A fake model and the AI consent switch, shared by the API tests."""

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

