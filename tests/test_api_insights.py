"""Insight cards: numbers from code, honest wording, never a model call on a page."""

import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.seed import DEMO_EMAIL, run_seed

DEMO_PW = "insight-test-password-1"


class Exploding:
    def chat_json(self, *a, **k):
        raise AssertionError("the model was asked")

    chat_text = chat_json


class Rephrasing:
    """Stand-in model: returns the template with the numbers kept (as the real one must)."""

    def __init__(self):
        self.calls = 0

    def chat_json(self, messages, schema):
        self.calls += 1
        raise __import__("app.ai", fromlist=["ModelUnavailable"]).ModelUnavailable("fake: use the template")

    chat_text = chat_json


@pytest.fixture()
def demo(monkeypatch):
    from app.services import accounts

    accounts._failures.clear()
    monkeypatch.setenv("DEMO_PASSWORD", DEMO_PW)
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        run_seed(db.session)
        db.session.commit()
    client = app.test_client()
    assert client.post("/api/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_PW}).status_code == 200
    yield app, client
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.mark.parametrize("lang", ["bg", "en"])
def test_insights_on_demo_data(demo, lang):
    app, client = demo
    app.extensions["elix_ai_client"] = Exploding()
    client.patch("/api/privacy", json={"ai_consent": False})
    client.set_cookie("elix_lang", lang)
    data = client.get("/api/insights").get_json()
    assert data["days_needed"] == 4 and data["items"]
    sleep = next(i for i in data["items"] if i["subject"] == "sleep_quality")
    assert sleep["kind"] == "factor" and sleep["enough_data"] is True
    assert sleep["evidence"]["with"]["count"] + sleep["evidence"]["without"]["count"] == sleep["days"]
    assert 1 <= sleep["evidence"]["with"]["avg_mood"] <= 5
    assert sleep["evidence"]["with"]["avg_mood"] < sleep["evidence"]["without"]["avg_mood"]
    assert sleep["difference"] < 0 and sleep["text_source"] == "template"
    # the sample size is in the sentence
    assert str(sleep["days"]) in sleep["text"]
    if lang == "en":
        assert "cause" in sleep["text"] and "not that one causes" in sleep["text"]
        assert any(i["kind"] == "weekday" for i in data["items"])


def test_pages_show_insights_without_the_model(demo):
    from tests.test_api_render import page_data

    app, client = demo
    app.extensions["elix_ai_client"] = Exploding()
    client.patch("/api/privacy", json={"ai_consent": True})
    data = page_data(client.get("/stats"))["insights"]
    assert data["items"] and data["days_needed"] == 4
    # the dashboard no longer shows insights, and still never calls the model
    assert client.get("/dashboard").status_code == 200


def test_api_with_consent_stores_the_wording(demo):
    app, client = demo
    fake = Rephrasing()
    app.extensions["elix_ai_client"] = fake
    client.patch("/api/privacy", json={"ai_consent": True})
    first = client.get("/api/insights").get_json()
    asked = fake.calls
    assert asked >= 1 and first["items"]
    # a failed model answer is kept only briefly, but within that time it is reused
    again = client.get("/api/insights").get_json()
    assert again == first and fake.calls == asked


def test_not_enough_data_for_a_new_user(signed_in):
    client, _ = signed_in
    client.post("/api/checkin", json={"mood": 3})
    data = client.get("/api/insights").get_json()
    assert data["days_needed"] == 4
    assert all(not i["enough_data"] and i["difference"] is None for i in data["items"])


def test_insights_are_private(signed_in, other_client):
    client, _ = signed_in
    for _ in range(3):
        client.post("/api/checkin", json={"mood": 5})
    other = other_client.get("/api/insights").get_json()
    assert all(i["days"] == 0 for i in other["items"])


def test_insights_need_sign_in(client, api_db):
    assert client.get("/api/insights").status_code == 401


@pytest.mark.parametrize("lang", ["bg", "en"])
def test_week_before_a_test_card(demo, lang):
    app, client = demo
    app.extensions["elix_ai_client"] = Exploding()
    client.patch("/api/privacy", json={"ai_consent": False})
    client.set_cookie("elix_lang", lang)
    card = next(i for i in client.get("/api/insights").get_json()["items"] if i["kind"] == "exam_week")
    assert card["enough_data"] is True and card["difference"] < 0
    assert card["evidence"]["with"]["count"] + card["evidence"]["without"]["count"] == card["days"]
    assert str(card["days"]) in card["text"]
    if lang == "en":
        assert card["text"].startswith("In the 7 days before a test") and "stress" in card["text"]
    else:
        assert card["text"].startswith("В 7-те дни преди")


def test_bar_labels_are_in_the_page_language(demo):
    app, client = demo
    app.extensions["elix_ai_client"] = Exploding()
    client.patch("/api/privacy", json={"ai_consent": False})
    labels = {}
    for lang in ("bg", "en"):
        client.set_cookie("elix_lang", lang)
        items = client.get("/api/insights").get_json()["items"]
        labels[lang] = {i["kind"] + ":" + str(i["subject"]): i["evidence"] for i in items}
    sleep_en = labels["en"]["factor:sleep_quality"]
    assert sleep_en["label_with"] == "Sleep quality ≤ 3" and sleep_en["label_without"] == "Sleep quality > 3"
    assert labels["bg"]["factor:sleep_quality"]["label_without"] == "другите дни" or "> 3" in labels["bg"]["factor:sleep_quality"]["label_without"]
    exam = labels["en"]["exam_week:None"]
    assert exam["label_with"] == "before a test" and exam["label_without"] == "other days"
    assert labels["bg"]["exam_week:None"]["label_with"] == "преди контролно"
    weekday = next(v for k, v in labels["en"].items() if k.startswith("weekday:"))
    assert weekday["label_with"].endswith("day") and weekday["label_without"] == "other days"
    for lang in labels:
        for evidence in labels[lang].values():
            assert evidence["label_with"] not in ("condition", "") and evidence["label_without"]
