"""Cache hashes, keep-alive, warm-up, and that no page render ever calls the model."""

from __future__ import annotations

import datetime as dt
import threading

import pytest
import requests

from app.ai import (
    ModelUnavailable,
    configure_limits,
    is_fresh,
    recommend_cached,
    recommendations_hash,
    summarize_cached,
    summary_hash,
    warm_up,
)
from app.ai import ollama

from .test_ai_core import WEEK, FakeClient, _entry

FACTORS = [{"date": "2026-11-02", "sleep_hours": 6, "stress_level": 4}]


# ---------- hashes ----------


def test_summary_hash_is_stable_and_ignores_order_and_text():
    first = summary_hash(WEEK, FACTORS, "week", "bg")
    assert first == summary_hash(list(reversed(WEEK)), FACTORS, "week", "bg")
    assert len(first) == 64

    renamed = [{**e, "body": "completely different words"} for e in WEEK]
    assert summary_hash(renamed, FACTORS, "week", "bg") == first


def test_summary_hash_changes_when_the_data_changes():
    base = summary_hash(WEEK, FACTORS, "week", "bg")
    changed_mood = [*WEEK[:-1], {**WEEK[-1], "mood_score": -2.0}]
    one_more = [*WEEK, _entry(7, 0.5, [("calm", 2)], ["other"])]

    assert summary_hash(changed_mood, FACTORS, "week", "bg") != base
    assert summary_hash(one_more, FACTORS, "week", "bg") != base
    assert summary_hash(WEEK, [], "week", "bg") != base
    assert summary_hash(WEEK, FACTORS, "month", "bg") != base
    assert summary_hash(WEEK, FACTORS, "week", "en") != base
    with pytest.raises(ValueError):
        summary_hash(WEEK, FACTORS, "year", "bg")


def test_summary_hash_changes_with_the_model(monkeypatch):
    base = summary_hash(WEEK, FACTORS, "week", "bg")
    monkeypatch.setenv("OLLAMA_MODEL", "another-model")
    assert summary_hash(WEEK, FACTORS, "week", "bg") != base


def test_recommendations_hash_changes_daily_and_with_preferences():
    day = dt.date(2026, 11, 18)
    base = recommendations_hash({"age_group": "14-16"}, WEEK, FACTORS, {"likes": ["музика"]}, "bg", day)
    assert base == recommendations_hash({"age_group": "14-16"}, WEEK, FACTORS, {"likes": ["музика"]}, "bg", day)
    assert base != recommendations_hash({"age_group": "14-16"}, WEEK, FACTORS, {"likes": ["музика"]}, "bg", day + dt.timedelta(days=1))
    assert base != recommendations_hash({"age_group": "14-16"}, WEEK, FACTORS, {"likes": ["спорт"]}, "bg", day)
    assert base != recommendations_hash({"age_group": "17-19"}, WEEK, FACTORS, {"likes": ["музика"]}, "bg", day)


def test_cache_kinds_and_sources_match_the_database_catalogue():
    import typing

    from app.ai.cache import Kind
    from app.ai.schemas import Source
    from app.models.catalog import AI_CACHE_KINDS, AI_CACHE_SOURCES

    assert set(typing.get_args(Kind)) == set(AI_CACHE_KINDS)
    assert set(typing.get_args(Source)) == set(AI_CACHE_SOURCES)


def test_is_fresh():
    assert is_fresh("abc", "abc") is True
    assert is_fresh("abc", "abd") is False
    assert is_fresh(None, "abc") is False


# ---------- cached results ----------


def test_summarize_cached_returns_hash_and_marks_fallbacks():
    good = summarize_cached(WEEK, FACTORS, "week", "bg", client=FakeClient({"text": "Тежка седмица."}))
    assert good.input_hash == summary_hash(WEEK, FACTORS, "week", "bg")
    assert good.kind == "summary_week" and good.cacheable is True
    assert good.result.text == "Тежка седмица."
    assert good.model_dump(mode="json")["result"]["entry_count"] == 5

    failed = summarize_cached(WEEK, FACTORS, "week", "bg", client=FakeClient(ModelUnavailable("down")))
    assert failed.cacheable is False and failed.result.source == "fallback"

    empty = summarize_cached([], [], "month", "en", client=FakeClient())
    assert empty.cacheable is True


def test_recommend_cached_marks_fallbacks_and_crisis():
    answer = {
        "items": [
            {"type": "breathing", "text": "In for 4, out for 6."},
            {"type": "habit", "text": "Phone away."},
            {"type": "goal", "text": "Text a friend."},
        ]
    }
    day = dt.date(2026, 11, 18)
    good = recommend_cached(None, WEEK, [], None, "en", day=day, client=FakeClient(answer))
    assert good.cacheable is True
    assert good.input_hash == recommendations_hash(None, WEEK, [], None, "en", day)

    failed = recommend_cached(None, WEEK, [], None, "en", day=day, client=FakeClient(ModelUnavailable("x")))
    assert failed.cacheable is False

    crisis_week = [*WEEK, _entry(8, -2.0, [("sadness", 5)], ["self"], crisis=True)]
    crisis = recommend_cached(None, crisis_week, [], None, "en", day=day, client=FakeClient())
    assert crisis.cacheable is True and crisis.result.crisis is True


# ---------- keep-alive and warm-up ----------


class _Ok:
    status_code = 200

    def json(self):
        return {"message": {"content": "{}"}}


def test_every_call_asks_ollama_to_keep_the_model_loaded(monkeypatch):
    sent = {}
    monkeypatch.setattr(requests, "post", lambda url, json, timeout: sent.update(json) or _Ok())
    ollama.OllamaClient(url="http://localhost:11434", model="m").chat_json([], {})
    assert sent["keep_alive"] == ollama.KEEP_ALIVE


def test_warm_up_loads_with_the_real_context_size(monkeypatch):
    sent = {}

    def fake_post(url, json, timeout):
        sent.update(url=url, body=json)
        return _Ok()

    monkeypatch.setattr(requests, "post", fake_post)
    assert warm_up("http://localhost:11434", "m") is True
    assert sent["url"].endswith("/api/generate")
    assert sent["body"]["prompt"] == ""
    assert sent["body"]["options"]["num_ctx"] == ollama.CONTEXT_TOKENS
    assert sent["body"]["keep_alive"] == ollama.KEEP_ALIVE


def test_warm_up_never_waits_or_raises(monkeypatch):
    def refused(*args, **kwargs):
        raise requests.ConnectionError()

    monkeypatch.setattr(requests, "post", refused)
    assert warm_up("http://localhost:11434", "m") is False

    # while a real call holds the only slot, warm-up is skipped at once
    configure_limits(max_concurrent=1, queue_wait=5)
    try:
        gate = ollama.model_gate()
        with gate:
            assert warm_up("http://localhost:11434", "m") is False
    finally:
        configure_limits(ollama.MAX_CONCURRENT_CALLS, ollama.QUEUE_WAIT_SECONDS)


# ---------- pages never call the model ----------

PAGES = [
    "/",
    "/dashboard",
    "/mood",
    "/analysis",
    "/mood-map",
    "/assistant",
    "/journal",
    "/stats",
    "/activities",
    "/settings",
]


class _NoModel:
    def __init__(self):
        self.calls = 0
        self.where: list[str] = []

    def chat_json(self, messages, schema):
        self.calls += 1
        raise AssertionError("a page render called the model")

    chat_text = chat_json


def test_no_page_render_calls_the_model(app, signed_in, monkeypatch):
    client, _ = signed_in
    # consent on, so any AI code a page might run would really try the model
    assert client.patch("/api/privacy", json={"ai_consent": True}).status_code == 200

    real_calls = []

    def no_network(*args, **kwargs):
        real_calls.append(args[0] if args else kwargs.get("url"))
        raise AssertionError("a page render tried to reach Ollama")

    guard = _NoModel()
    # data to render: entries created while the model is "down", so they exist without analysis
    app.extensions["elix_ai_client"] = FakeClient(*[ModelUnavailable("down")] * 4)
    for text in ("Тежко контролно днес.", "Great day at the lake."):
        assert client.post("/api/journal", json={"body": text}).status_code in (200, 201)

    app.extensions["elix_ai_client"] = guard
    monkeypatch.setattr(requests, "post", no_network)
    monkeypatch.setattr(requests, "get", no_network)

    entries = client.get("/api/journal").get_json()
    entry_ids = [e["id"] for e in (entries.get("entries") or entries.get("items") or [])]
    assert len(entry_ids) == 2
    pages = [*PAGES, *[f"/journal/{i}" for i in entry_ids]]

    for locale in ("bg", "en"):
        client.get(f"/lang/{locale}")
        for page in pages:
            res = client.get(page)
            assert res.status_code == 200, (locale, page, res.status_code)

    assert guard.calls == 0
    assert real_calls == []


def test_server_start_does_not_block_on_the_model(monkeypatch):
    """Creating the app must not wait for Ollama, even when it hangs."""
    started = threading.Event()

    def hanging_post(*args, **kwargs):
        started.set()
        threading.Event().wait(3)
        raise requests.Timeout()

    monkeypatch.setattr(requests, "post", hanging_post)
    from app import create_app
    from app.config import TestConfig

    import time

    begin = time.monotonic()
    create_app(TestConfig)
    assert time.monotonic() - begin < 2
