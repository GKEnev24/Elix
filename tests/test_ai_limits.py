"""Concurrency limit, oversized input and no-leak error handling in app.ai."""

from __future__ import annotations

import threading
import time

import pytest
import requests

from app.ai import ModelBusy, ModelUnavailable, analyze_entry, configure_limits, reply
from app.ai import ollama
from app.ai.analyze import MAX_ENTRY_CHARS, shorten_for_model
from app.ai.chat import MAX_MESSAGE_CHARS

from .test_ai_core import GOOD, FakeClient


class _Ok:
    status_code = 200

    def json(self):
        return {"message": {"content": '{"reply": "ok", "crisis": false}'}}


@pytest.fixture()
def limits():
    """Restore the default limit after each test."""
    yield configure_limits
    configure_limits(ollama.MAX_CONCURRENT_CALLS, ollama.QUEUE_WAIT_SECONDS)


def test_only_the_allowed_number_of_calls_run_at_once(monkeypatch, limits):
    limits(max_concurrent=2, queue_wait=5)
    running = 0
    peak = 0
    lock = threading.Lock()

    def slow_post(*args, **kwargs):
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        time.sleep(0.1)
        with lock:
            running -= 1
        return _Ok()

    monkeypatch.setattr(requests, "post", slow_post)
    client = ollama.OllamaClient(url="http://localhost:11434", model="m")
    threads = [threading.Thread(target=client.chat_text, args=([],)) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert peak == 2


def test_a_full_queue_fails_fast_with_model_busy(monkeypatch, limits):
    limits(max_concurrent=1, queue_wait=0.2)
    release = threading.Event()
    started = threading.Event()

    def blocking_post(*args, **kwargs):
        started.set()
        release.wait(5)
        return _Ok()

    monkeypatch.setattr(requests, "post", blocking_post)
    client = ollama.OllamaClient(url="http://localhost:11434", model="m")
    holder = threading.Thread(target=client.chat_text, args=([],))
    holder.start()
    started.wait(5)
    try:
        begin = time.monotonic()
        with pytest.raises(ModelBusy):
            client.chat_text([])
        assert time.monotonic() - begin < 2
    finally:
        release.set()
        holder.join()

    # the slot is free again afterwards
    assert client.chat_text([]) == '{"reply": "ok", "crisis": false}'


def test_model_busy_is_a_model_unavailable():
    assert issubclass(ModelBusy, ModelUnavailable)


def test_busy_analysis_raises_without_retrying():
    client = FakeClient(ModelBusy("busy"))
    with pytest.raises(ModelBusy):
        analyze_entry("Тежък ден в училище.", "bg", client=client)
    assert len(client.calls) == 1


def test_busy_chat_says_so_in_the_users_language():
    result = reply([], "Здрасти", None, "bg", client=FakeClient(ModelBusy("busy")))
    assert result.source == "fallback"
    assert "Опитай пак" in result.text
    english = reply([], "Hi", None, "en", client=FakeClient(ModelBusy("busy")))
    assert "try again" in english.text


# ---------- oversized input ----------


def test_long_entry_is_shortened_before_the_model():
    text = "начало " + "дълъг текст " * 2000 + " край"
    client = FakeClient(GOOD)
    analyze_entry(text, "bg", client=client)
    sent = client.calls[0][0][-1]["content"]
    assert len(sent) <= MAX_ENTRY_CHARS
    assert sent.startswith("начало") and sent.endswith("край")


def test_crisis_keyword_is_found_even_beyond_the_model_limit():
    text = "Обикновен ден. " * 400 + "Понякога не ми се живее."
    result = analyze_entry(text, "bg", client=FakeClient(GOOD))
    assert result.crisis is True


def test_shorten_keeps_short_text_unchanged():
    assert shorten_for_model("  кратко  ", 100) == "кратко"
    assert len(shorten_for_model("x" * 5000, 300)) <= 300


def test_long_chat_message_is_cut_before_the_model():
    client = FakeClient({"reply": "ok", "crisis": False})
    reply([], "а" * 50_000, None, "bg", client=client)
    assert len(client.calls[0][0][-1]["content"]) == MAX_MESSAGE_CHARS


def test_whole_prompt_stays_inside_the_model_context():
    """Rough budget check: about 3 characters per token for Bulgarian."""
    from app.ai.prompts import analysis_messages, chat_system_prompt

    analysis = analysis_messages("я" * MAX_ENTRY_CHARS, "bg")
    analysis_chars = sum(len(m["content"]) for m in analysis)

    client = FakeClient({"reply": "ok", "crisis": False})
    history = [{"role": r, "content": "я" * 900} for r in ("user", "assistant") * 10]
    reply(history, "я" * 50_000, {"summary": "я" * 5000}, "bg", client=client)
    chat_chars = sum(len(m["content"]) for m in client.calls[0][0])

    budget_chars = (ollama.CONTEXT_TOKENS - ollama.MAX_ANSWER_TOKENS) * 3
    assert analysis_chars < budget_chars * 1.2  # examples are mostly Latin JSON, denser than 3 chars/token
    # The chat prompt is mostly English instructions, denser than 3 chars/token.
    # Measured on the real model: 3111 tokens with 3000 history chars, so the
    # history cap is now 2500 to stay under the 3196 tokens available.
    assert chat_chars < budget_chars * 1.25
    # the context block is cut in chat.py before it reaches the system prompt
    assert len(chat_system_prompt("bg", "")) < 6000


# ---------- nothing private in errors ----------


@pytest.mark.parametrize(
    "fake",
    [
        lambda *a, **k: (_ for _ in ()).throw(requests.Timeout("secret diary text")),
        lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("secret diary text")),
    ],
)
def test_errors_carry_no_chained_exception(monkeypatch, fake):
    monkeypatch.setattr(requests, "post", fake)
    client = ollama.OllamaClient(url="http://localhost:11434", model="m")
    with pytest.raises(ModelUnavailable) as error:
        client.chat_json([{"role": "user", "content": "secret diary text"}], {})
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__ is True
    assert "secret" not in str(error.value)


def test_invalid_json_error_does_not_keep_the_answer(monkeypatch):
    class _Bad:
        status_code = 200

        def json(self):
            return {"message": {"content": "secret diary text that is not json"}}

    monkeypatch.setattr(requests, "post", lambda *a, **k: _Bad())
    client = ollama.OllamaClient(url="http://localhost:11434", model="m")
    with pytest.raises(Exception) as error:
        client.chat_json([], {})
    assert error.value.__cause__ is None and error.value.__suppress_context__ is True
    assert "secret" not in str(error.value)
