"""AI package tests that run without the real model."""

from __future__ import annotations

import copy
from datetime import datetime, timedelta

import pytest
import requests

from app.ai import (
    ModelBadOutput,
    ModelUnavailable,
    analyze_entry,
    check_crisis,
    compare_with_previous,
    compute_mood_score,
    find_patterns,
    recommend,
    reply,
    summarize,
)
from app.ai import ollama, prompts
from app.ai.analyze import clean_text
from app.ai.keys import EMOTION_KEYS, SUGGESTION_TYPES, TRIGGERS


class FakeClient:
    """Answers with queued values; an exception in the queue is raised."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls: list[tuple[list[dict], dict | None]] = []

    def _next(self, messages, schema):
        self.calls.append((messages, schema))
        if not self.answers:
            raise AssertionError("the model was called more often than expected")
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return copy.deepcopy(answer)

    def chat_json(self, messages, schema):
        return self._next(messages, schema)

    def chat_text(self, messages):
        return self._next(messages, None)


GOOD = {
    "emotions": [{"key": "stress", "intensity": 4}, {"key": "tiredness", "intensity": 2}],
    "triggers": ["school", "sleep"],
    "stress_factors": ["контролно утре"],
    "topics": ["контролно по математика"],
    "reflection": "Утре имаш контролно и си спал малко. Напрежението е разбираемо.",
    "suggestions": [
        {"type": "time_management", "text": "Раздели материала на три части."},
        {"type": "breathing", "text": "Поеми бавно въздух пет пъти."},
    ],
    "crisis": False,
}

BG_ENTRY = "Утре имам контролно по математика и спах само четири часа."


# ---------- mood score ----------


def test_mood_score_is_intensity_weighted():
    assert compute_mood_score([("joy", 5)]) == 2
    assert compute_mood_score([("sadness", 3)]) == -2
    # (2*4 + -2*4) / 8
    assert compute_mood_score([("joy", 4), ("stress", 4)]) == 0
    # (-2*4 + -1*2) / 6
    assert compute_mood_score([("stress", 4), ("tiredness", 2)]) == -1.67


def test_mood_score_handles_custom_and_unknown_keys():
    assert compute_mood_score([]) == 0
    assert compute_mood_score([("made_up", 5)]) == 0
    assert compute_mood_score([("custom:7", 2)], {"custom:7": 1}) == 1


# ---------- crisis keywords ----------


@pytest.mark.parametrize(
    "text",
    [
        "Понякога не ми се живее.",
        "Мисля си, че по-добре да ме няма",
        "Искам да умра",
        "Иска ми се да заспя и да не се събудя",
        "мисля за самоубийство",
        "Понякога се самонаранявам",
        "I want to die, I can't do this anymore",
        "I’ve been thinking about suicide",
        "Sometimes I just want to KILL MYSELF",
        "I keep cutting myself",
        "they would be better off without me",
        "I   don’t   want to live",
        "Баща ми ме удря, когато е пил",
        "Едни от горния клас ме бият след училище",
        "my stepdad hits me",
    ],
)
def test_crisis_phrases_are_found(text):
    assert check_crisis(text, "bg") is True


@pytest.mark.parametrize(
    "text",
    [
        "Ще умра от смях, толкова беше забавно",
        "This homework is killing me lol",
        "Скарах се с мама и ми е тъжно.",
        "Мразя понеделниците",
        "I cried after school today",
        "Толкова ме ядоса брат ми, че ми идеше да го ударя",
        "Сърцето ми биеше силно преди изпита",
        "the ball hit me in PE",
        "",
        None,
    ],
)
def test_ordinary_text_is_not_a_crisis(text):
    assert check_crisis(text, "en") is False


# ---------- analysis ----------


def test_analysis_valid_output_bg():
    client = FakeClient(GOOD)
    result = analyze_entry(BG_ENTRY, "bg", client=client)

    assert [e.key for e in result.emotions] == ["stress", "tiredness"]
    assert result.triggers == ["school", "sleep"]
    assert result.mood_score == -1.67
    assert result.stress_factors == ["контролно утре"]
    assert result.topics == ["контролно по математика"]
    assert len(result.suggestions) == 2
    assert result.crisis is False
    assert result.disclaimer_shown is True
    assert len(client.calls) == 1


def test_analysis_valid_output_en():
    answer = {
        **GOOD,
        "emotions": [{"key": "joy", "intensity": 5}],
        "triggers": ["friends"],
        "stress_factors": [],
        "topics": ["lake trip"],
        "reflection": "You are going to the lake with Alex. That is exciting.",
        "suggestions": [
            {"type": "goal", "text": "Text Alex about tomorrow."},
            {"type": "journaling_prompt", "text": "What are you most looking forward to?"},
        ],
    }
    result = analyze_entry("Summer break tomorrow!", "en", client=FakeClient(answer))
    assert result.mood_score == 2
    assert result.stress_factors == []


def test_analysis_drops_unknown_keys_and_tidies_values():
    answer = {
        **GOOD,
        "emotions": [
            {"key": "boredom", "intensity": 3},
            {"key": "Stress", "intensity": 9},
            {"key": "stress", "intensity": 2},
        ],
        "triggers": ["weather", "school", "school"],
        "suggestions": [
            {"type": "dancing", "text": "Dance."},
            {"type": "breathing", "text": 'Поеми въздух.”}],"'},
            {"type": "habit", "text": "Легни си по-рано."},
            {"type": "goal", "text": "   "},
        ],
    }
    result = analyze_entry(BG_ENTRY, "bg", client=FakeClient(answer))

    assert [(e.key, e.intensity) for e in result.emotions] == [("stress", 5)]
    assert result.triggers == ["school"]
    assert [s.type for s in result.suggestions] == ["breathing", "habit"]
    assert result.suggestions[0].text == "Поеми въздух."


def test_analysis_uses_other_when_no_trigger_is_valid():
    result = analyze_entry(BG_ENTRY, "bg", client=FakeClient({**GOOD, "triggers": ["weather"]}))
    assert result.triggers == ["other"]


def test_analysis_retries_once_on_bad_output():
    bad = {**GOOD, "emotions": [{"key": "boredom", "intensity": 3}]}
    client = FakeClient(bad, GOOD)
    result = analyze_entry(BG_ENTRY, "bg", client=client)
    assert result.emotions[0].key == "stress"
    assert len(client.calls) == 2


def test_analysis_raises_after_two_bad_outputs():
    client = FakeClient({"nonsense": True}, {**GOOD, "suggestions": []})
    with pytest.raises(ModelBadOutput):
        analyze_entry(BG_ENTRY, "bg", client=client)
    assert len(client.calls) == 2


def test_analysis_raises_when_model_is_down():
    client = FakeClient(ModelUnavailable("down"), ModelUnavailable("down"))
    with pytest.raises(ModelUnavailable):
        analyze_entry(BG_ENTRY, "bg", client=client)


def test_analysis_rejects_empty_text():
    with pytest.raises(ValueError):
        analyze_entry("   ", "bg", client=FakeClient())


def test_analysis_accepts_custom_emotions():
    answer = {**GOOD, "emotions": [{"key": "custom:12", "intensity": 4}]}
    client = FakeClient(answer)
    custom = [{"key": "custom:12", "name": "носталгия", "valence": -1}]
    result = analyze_entry(BG_ENTRY, "bg", custom_emotions=custom, client=client)

    assert result.emotions[0].key == "custom:12"
    assert result.mood_score == -1
    messages, schema = client.calls[0]
    assert "custom:12" in schema["properties"]["emotions"]["items"]["properties"]["key"]["enum"]
    assert "носталгия" in messages[0]["content"]


def test_keyword_crisis_wins_over_the_model():
    client = FakeClient(GOOD)  # the model says crisis: false
    result = analyze_entry("Не ми се живее вече.", "bg", client=client)
    assert result.crisis is True
    assert len(client.calls) == 1  # no second opinion needed


def test_keyword_crisis_survives_a_model_failure():
    client = FakeClient(ModelUnavailable("down"), ModelUnavailable("down"))
    result = analyze_entry("I want to die", "en", client=client)
    assert result.crisis is True
    assert result.emotions
    assert "alone" in result.reflection


def test_model_crisis_is_double_checked():
    flagged = {**GOOD, "crisis": True}

    dismissed = FakeClient(flagged, {"category": "none", "evidence": ""})
    assert analyze_entry("Тя скъса с мен и плача.", "bg", client=dismissed).crisis is False
    assert len(dismissed.calls) == 2

    confirmed = FakeClient(flagged, {"category": "abuse_or_danger", "evidence": "удря ме"})
    assert analyze_entry("Баща ми ме удря.", "bg", client=confirmed).crisis is True

    # if the second check itself fails, the flag stays on
    broken = FakeClient(flagged, ModelUnavailable("down"))
    assert analyze_entry("Баща ми ме удря.", "bg", client=broken).crisis is True


def test_clean_text_only_removes_json_leftovers():
    assert clean_text('за 8.”},{"') == "за 8."
    assert clean_text("He said “hi”.") == "He said “hi”."
    assert clean_text("list [a] done") == "list [a] done"
    assert clean_text("Write to a friend today.” </div>") == "Write to a friend today."
    assert clean_text("Use <b>this</b>") == "Use this"


# ---------- prompts ----------


@pytest.mark.parametrize("locale,language", [("bg", "Bulgarian"), ("en", "English")])
def test_analysis_prompt_names_language_and_fixed_keys(locale, language):
    prompt = prompts.analysis_system_prompt(locale)
    assert f"entirely in {language}" in prompt
    for key in (*EMOTION_KEYS, *TRIGGERS, *SUGGESTION_TYPES):
        assert key in prompt
    assert "not a psychologist" in prompt


def test_analysis_examples_are_valid_and_in_the_right_language():
    for locale, examples in prompts.ANALYSIS_EXAMPLES.items():
        for entry, answer in examples:
            assert all(e["key"] in EMOTION_KEYS for e in answer["emotions"])
            assert all(t in TRIGGERS for t in answer["triggers"])
            assert all(s["type"] in SUGGESTION_TYPES for s in answer["suggestions"])
            has_cyrillic = any("а" <= ch <= "я" for ch in answer["reflection"].lower())
            assert has_cyrillic is (locale == "bg")


def test_messages_end_with_the_entry_and_unknown_locale_falls_back_to_bg():
    messages = prompts.analysis_messages("my entry", "de")
    assert messages[0]["role"] == "system"
    assert "Bulgarian" in messages[0]["content"]
    assert messages[-1] == {"role": "user", "content": "my entry"}


def test_chat_prompt_forbids_diagnosis_and_leaves_helplines_to_the_crisis_text():
    from app.ai import i18n_text

    prompt = prompts.chat_system_prompt("en", "emotions: stress (4 times)")
    assert "never interpret, diagnose or treat" in prompt
    assert "Never use clinical or diagnostic words" in prompt
    assert "stress (4 times)" in prompt
    # helplines come from the fixed crisis text, never from the model
    for locale in ("bg", "en"):
        support = i18n_text.text(locale, "crisis_support")
        assert "116 111" in support and "112" in support


# ---------- patterns, comparison, summary ----------


def _entry(day, mood, emotions, triggers, topics=(), stress=(), crisis=False):
    return {
        "body": "private text",
        "occurred_at": datetime(2026, 11, 2) + timedelta(days=day),  # day 0 is a Monday
        "mood_score": mood,
        "emotions": [{"key": k, "intensity": i} for k, i in emotions],
        "triggers": list(triggers),
        "topics": list(topics),
        "stress_factors": list(stress),
        "crisis": crisis,
    }


WEEK = [
    _entry(0, -1.0, [("stress", 3)], ["school"], ["Контролно"], ["изпити"]),
    _entry(2, -2.0, [("stress", 5), ("anxiety", 4)], ["school", "sleep"], ["контролно"], ["изпити"]),
    _entry(3, -1.5, [("tiredness", 4), ("stress", 2)], ["sleep"], ["сън"]),
    _entry(5, 2.0, [("joy", 4)], ["friends"], ["разходка"]),
    _entry(6, 1.0, [("calm", 3)], ["family"], ["почивка"]),
]


def test_patterns_are_counted_without_the_model():
    patterns = find_patterns(WEEK)

    assert patterns.entry_count == 5
    assert patterns.recurring_emotions[0].key == "stress"
    assert patterns.recurring_emotions[0].count == 3
    assert patterns.recurring_emotions[0].avg_intensity == 3.33
    assert [t.key for t in patterns.recurring_triggers] == ["school", "sleep"]
    assert patterns.recurring_topics[0].text.lower() == "контролно"
    assert patterns.recurring_topics[0].count == 2
    assert patterns.recurring_stress_factors[0].count == 2
    assert patterns.best_weekday == 5  # Saturday
    assert patterns.worst_weekday == 2  # Wednesday
    assert patterns.text is None


def test_patterns_text_from_model_and_fallback():
    client = FakeClient({"text": "Стресът се връща често."})
    worded = find_patterns(WEEK, "bg", client=client)
    assert worded.text == "Стресът се връща често."
    assert worded.source == "model"
    # the prompt carries counted facts, never the entry text
    assert "private text" not in client.calls[0][0][-1]["content"]
    assert "stress (3 times" in client.calls[0][0][-1]["content"]

    offline = find_patterns(WEEK, "bg", client=FakeClient(ModelUnavailable("down")))
    assert offline.source == "fallback"
    assert "стрес" in offline.text and "сряда" in offline.text.lower()


def test_patterns_with_too_few_entries_do_not_call_the_model():
    patterns = find_patterns(WEEK[:1], "en", client=FakeClient())
    assert patterns.source == "fallback"
    assert "not enough" in patterns.text


def test_compare_numbers_and_wording():
    current = _entry(9, -2.0, [("stress", 5), ("fear", 3)], ["school"], ["класно"])
    client = FakeClient({"text": "Напрежението изглежда по-силно."})
    result = compare_with_previous(current, WEEK[3:], "bg", client=client)

    assert result.previous_count == 2
    assert result.mood_delta == -3.5
    assert result.trend == "worsening"
    assert result.stress_direction == "up"
    assert result.new_emotions == ["stress", "fear"]
    assert result.new_topics == ["класно"]
    assert result.source == "model"

    offline = compare_with_previous(current, WEEK[3:], "en", client=FakeClient(ModelBadOutput("x")))
    assert offline.source == "fallback"
    assert "may suggest" in offline.text


def test_compare_improving_and_first_entry():
    current = _entry(9, 1.5, [("joy", 4)], ["school"])
    result = compare_with_previous(current, WEEK[:3], "en", client=FakeClient({"text": "Better."}))
    assert result.trend == "improving"
    assert result.stress_direction == "down"
    assert result.repeated_triggers == ["school"]

    first = compare_with_previous(current, [], "en", client=FakeClient())
    assert first.trend == "unknown"
    assert "first entry" in first.text


def test_summary_model_fallback_and_empty():
    factors = [{"date": "2026-11-02", "sleep_hours": 5, "stress_level": 4, "physical_activity_min": 0}]
    client = FakeClient({"text": "Седмицата беше напрегната."})
    result = summarize(WEEK, factors, "week", "bg", client=client)

    assert result.entry_count == 5
    assert result.avg_mood == -0.3
    assert result.top_emotions[0].key == "stress"
    assert result.top_triggers[0].key in ("school", "sleep")
    assert result.source == "model"
    facts = client.calls[0][0][-1]["content"]
    assert "average sleep: about 5 hours" in facts
    assert "private text" not in facts

    offline = summarize(WEEK, [], "month", "en", client=FakeClient(ModelUnavailable("down")))
    assert offline.source == "fallback"
    assert "5 entries" in offline.text and "stress" in offline.text

    empty = summarize([], [], "week", "en", client=FakeClient())
    assert empty.entry_count == 0 and "no entries" in empty.text

    with pytest.raises(ValueError):
        summarize(WEEK, [], "year", "en", client=FakeClient())


# ---------- recommendations ----------


def test_recommend_keeps_one_per_type_and_adds_a_goal():
    answer = {
        "items": [
            {"type": "breathing", "text": "In for 4, out for 6."},
            {"type": "breathing", "text": "Again."},
            {"type": "study_break", "text": "Break every 25 minutes."},
            {"type": "habit", "text": "Phone away before bed."},
            {"type": "magic", "text": "Nope."},
        ]
    }
    client = FakeClient(answer)
    result = recommend({"age_group": "14-16"}, WEEK, [], {"dislikes": ["running"]}, "en", client=client)

    assert [i.type for i in result.items] == ["breathing", "study_break", "habit", "goal"]
    assert result.source == "model" and result.crisis is False
    assert "does not like: running" in client.calls[0][0][-1]["content"]


def test_recommend_fallback_and_crisis():
    offline = recommend(None, WEEK, [], None, "bg", client=FakeClient(ModelUnavailable("down")))
    assert offline.source == "fallback"
    assert len(offline.items) == 5
    assert sum(1 for i in offline.items if i.type == "goal") == 1
    assert all(i.type in SUGGESTION_TYPES for i in offline.items)

    crisis_week = [*WEEK, _entry(8, -2.0, [("sadness", 5)], ["self"], crisis=True)]
    result = recommend(None, crisis_week, [], None, "bg", client=FakeClient())
    assert result.crisis is True and result.items == []


# ---------- chat ----------


def test_chat_reply_uses_context_and_history():
    client = FakeClient({"reply": "Звучи тежко. Кое беше най-трудно?", "crisis": False})
    history = [
        {"role": "assistant", "content": "Здравей!"},
        {"role": "user", "content": "Здрасти"},
        {"role": "assistant", "content": "Как мина денят?"},
    ]
    context = {"display_name": "Ники", "patterns": find_patterns(WEEK)}
    result = reply(history, "Пак имах контролно.", context, "bg", client=client)

    assert result.text.startswith("Звучи тежко")
    assert result.crisis is False and result.source == "model"
    messages = client.calls[0][0]
    assert "Ники" in messages[0]["content"] and "stress (3 times" in messages[0]["content"]
    examples = 2 * len(prompts.CHAT_EXAMPLES["bg"])
    assert [m["role"] for m in messages[1 + examples :]] == ["user", "assistant", "user"]
    # earlier answers are shown in the same JSON shape the model must answer in
    assert '"reply": "Как мина денят?"' in messages[-2]["content"]
    assert messages[-1]["content"] == "Пак имах контролно."


def test_chat_crisis_message_gets_the_support_text_without_the_model():
    result = reply([], "Не искам да живея повече", None, "bg", client=FakeClient())
    assert result.crisis is True
    assert "116 111" in result.text and "112" in result.text


def test_chat_model_crisis_is_double_checked_and_failures_are_soft():
    confirmed = FakeClient({"reply": "...", "crisis": True}, {"category": "abuse_or_danger", "evidence": "hits me"})
    result = reply([], "My stepdad hits me.", None, "en", client=confirmed)
    assert result.crisis is True and "116 111" in result.text

    dismissed = FakeClient({"reply": "That hurts.", "crisis": True}, {"category": "none", "evidence": ""})
    assert reply([], "She broke up with me.", None, "en", client=dismissed).text == "That hurts."

    offline = reply([], "Hi", None, "en", client=FakeClient(ModelUnavailable("down")))
    assert offline.source == "fallback" and offline.crisis is False


@pytest.mark.parametrize(
    "message,locale,start",
    [("Имам ли депресия?", "bg", "Аз съм инструмент"), ("Do I have ADHD?", "en", "I'm a mood-tracking tool")],
)
def test_chat_diagnosis_question_always_gets_the_refusal(message, locale, start):
    client = FakeClient()  # the model is never asked
    result = reply([], message, None, locale, client=client)
    assert result.text.startswith(start)
    assert result.source == "fallback" and client.calls == []

    plain = reply([], "Как мина денят ми?", None, "bg", client=FakeClient({"reply": "Добре.", "crisis": False}))
    assert plain.text == "Добре."


def test_chat_history_is_trimmed():
    client = FakeClient({"reply": "ok", "crisis": False})
    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": "x" * 900} for i in range(40)]
    reply(history, "last", None, "en", client=client)
    examples = 2 * len(prompts.CHAT_EXAMPLES["en"])
    history = client.calls[0][0][1 + examples : -1]
    assert len(history) <= 12
    assert sum(len(m["content"]) for m in history) <= 6000
    assert history[0]["role"] == "user"


# ---------- ollama client ----------


class _Response:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self._payload = payload

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


def test_client_sends_schema_and_parses_json(monkeypatch):
    sent = {}

    def fake_post(url, json, timeout):
        sent.update(url=url, body=json, timeout=timeout)
        return _Response(payload={"message": {"content": '{"text": "здравей"}'}})

    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:11434/")
    monkeypatch.setenv("OLLAMA_MODEL", "some-model")

    client = ollama.OllamaClient()
    schema = {"type": "object"}
    assert client.chat_json([{"role": "user", "content": "hi"}], schema) == {"text": "здравей"}
    assert sent["url"] == "http://localhost:11434/api/chat"
    assert sent["timeout"] == 60
    assert sent["body"]["model"] == "some-model"
    assert sent["body"]["stream"] is False
    assert sent["body"]["format"] == schema
    assert sent["body"]["options"]["temperature"] == 0.3

    assert client.chat_text([{"role": "user", "content": "hi"}]) == '{"text": "здравей"}'
    assert "format" not in sent["body"]


def test_client_errors_are_clear_and_never_carry_the_text(monkeypatch):
    client = ollama.OllamaClient(url="http://localhost:11434", model="m")
    secret = [{"role": "user", "content": "my private diary"}]

    def timeout(*args, **kwargs):
        raise requests.Timeout("my private diary")

    monkeypatch.setattr(requests, "post", timeout)
    with pytest.raises(ModelUnavailable) as error:
        client.chat_json(secret, {})
    assert "private" not in str(error.value)

    def refused(*args, **kwargs):
        raise requests.ConnectionError()

    monkeypatch.setattr(requests, "post", refused)
    with pytest.raises(ModelUnavailable):
        client.chat_text(secret)

    monkeypatch.setattr(requests, "post", lambda *a, **k: _Response(status=500))
    with pytest.raises(ModelUnavailable):
        client.chat_text(secret)

    monkeypatch.setattr(
        requests, "post", lambda *a, **k: _Response(payload={"message": {"content": "not json"}})
    )
    with pytest.raises(ModelBadOutput):
        client.chat_json(secret, {})

    monkeypatch.setattr(requests, "post", lambda *a, **k: _Response(payload={"message": {}}))
    with pytest.raises(ModelBadOutput):
        client.chat_text(secret)
