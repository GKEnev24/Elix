"""The chat: a neutral reflection journal that hears the story, mirrors the
student's own words, logs feelings with ratings and checks them. Never diagnoses."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from . import i18n_text
from .analyze import clean_text, confirm_crisis
from .crisis import check_crisis
from .keys import EMOTION_KEYS, TRIGGERS, normalize_locale
from .ollama import AIError, ChatClient, Message, ModelBusy, get_client
from .patterns import describe_patterns
from .prompts import CLINICAL_TERMS, chat_example_messages, chat_system_prompt
from .schemas import ChatLog, ChatReply, EmotionScore, Patterns, RawChat, RawChatLog

CHAT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "crisis": {"type": "boolean"},
        "log": {
            "type": "object",
            "properties": {
                "event": {"type": "string"},
                "people": {"type": "array", "maxItems": 5, "items": {"type": "string"}},
                "emotions": {
                    "type": "array",
                    "maxItems": 4,
                    "items": {
                        "type": "object",
                        "properties": {
                            "key": {"type": "string", "enum": list(EMOTION_KEYS)},
                            "intensity": {"type": "integer", "minimum": 1, "maximum": 5},
                        },
                        "required": ["key", "intensity"],
                    },
                },
                "triggers": {"type": "array", "maxItems": 3, "items": {"type": "string", "enum": list(TRIGGERS)}},
                "energy": {"type": "integer", "minimum": 0, "maximum": 5},
            },
            "required": ["event", "emotions", "triggers"],
        },
    },
    "required": ["reply", "crisis"],
}

_CLINICAL = re.compile("|".join(re.escape(t) for t in CLINICAL_TERMS), re.IGNORECASE)


def uses_clinical_terms(text: str) -> bool:
    return bool(_CLINICAL.search(text))


def _to_log(raw: RawChatLog | None) -> ChatLog | None:
    """Keep only valid keys; no log at all without at least one valid emotion."""
    if raw is None:
        return None
    emotions: list[EmotionScore] = []
    for item in raw.emotions:
        key = item.key.strip().lower()
        if key in EMOTION_KEYS and all(e.key != key for e in emotions):
            emotions.append(EmotionScore(key=key, intensity=min(5, max(1, round(item.intensity)))))
    if not emotions:
        return None
    triggers = [t for t in dict.fromkeys(x.strip().lower() for x in raw.triggers) if t in TRIGGERS][:3]
    energy = round(raw.energy) if raw.energy is not None and 1 <= raw.energy <= 5 else None
    return ChatLog(
        event=clean_text(raw.event)[:120],
        people=[clean_text(p)[:40] for p in raw.people if clean_text(p)][:5],
        emotions=emotions[:4],
        triggers=triggers or ["other"],
        energy=energy,
    )

# Everything must fit the 4096-token model context next to the ~900-token system
# prompt and the answer. Bulgarian runs about 3 characters a token.
MAX_HISTORY_MESSAGES = 12
MAX_HISTORY_CHARS = 2500  # measured: with 3000 the largest chat prompt was 3111 tokens
MAX_MESSAGE_CHARS = 1000
MAX_CONTEXT_CHARS = 1200


def _get(source: Any, name: str) -> Any:
    if source is None:
        return None
    if isinstance(source, Mapping):
        return source.get(name)
    return getattr(source, name, None)


def _history(conversation: Any) -> list[Message]:
    """The last few messages as chat turns, newest kept, oldest dropped first."""
    turns: list[Message] = []
    for item in conversation or []:
        role = _get(item, "role")
        content = (_get(item, "content") or "").strip()
        if role in ("user", "assistant") and content:
            turns.append({"role": role, "content": content[:MAX_MESSAGE_CHARS]})

    kept: list[Message] = []
    size = 0
    for turn in reversed(turns[-MAX_HISTORY_MESSAGES:]):
        size += len(turn["content"])
        if size > MAX_HISTORY_CHARS:
            break
        kept.append(turn)
    kept.reverse()
    # the model expects the history to start with the user
    while kept and kept[0]["role"] != "user":
        kept.pop(0)
    return kept


def _context(user_context: Any) -> str:
    """What the diary shows, as a few plain lines. Free text is cut short."""
    lines: list[str] = []
    name = _get(user_context, "display_name")
    if name:
        lines.append(f"first name: {str(name).strip()[:40]}")

    patterns = _get(user_context, "patterns")
    if patterns is not None:
        try:
            parsed = patterns if isinstance(patterns, Patterns) else Patterns.model_validate(patterns)
        except ValidationError:
            parsed = None
        if parsed is not None and parsed.entry_count:
            lines.append(describe_patterns(parsed))

    for field, label in (("summary", "this week in short"), ("goals", "current goals")):
        value = _get(user_context, field)
        if value:
            if isinstance(value, (list, tuple)):
                value = ", ".join(str(v) for v in value)
            lines.append(f"{label}: {str(value).strip()}")
    return "\n".join(lines)[:MAX_CONTEXT_CHARS]


# Questions about a condition or a diagnosis. The small model tends to skip the
# "I can't tell you that" part, so the answer always starts with a fixed sentence.
_DIAGNOSIS_WORDS = re.compile(
    r"депрес|диагно|разстройств|биполяр|адхд|хиперактив|аутиз|анорекс|булими|паническ|"
    r"психично болн|луд ли съм|лекарств|антидепресант|"
    r"depress|diagnos|disorder|bipolar|adhd|autis|anorexi|bulimi|panic attack|"
    r"mentally ill|am i crazy|medication|antidepressant",
    re.IGNORECASE,
)


def is_diagnosis_question(message: str) -> bool:
    return bool(_DIAGNOSIS_WORDS.search(message))


# Questions about the assistant itself and about the server get fixed, honest
# answers: the small model either dodges them or makes things up.
# Only questions aimed at the assistant itself ("which AI model are you?"),
# never ordinary sentences that happen to contain "model" or "server".
_ABOUT_ASSISTANT = re.compile(
    r"(кой|какъв|каква)\s+(ai\s+|ии\s+)?(модел|model|бот|програма|ai|ии)\s+си"
    r"|(ai|ии|бот|робот|човек|програма|chatgpt|gpt)\s+ли\s+си"
    r"|\b(gemma|qwen|llama|ollama|chatgpt)\b.*\bли\b"
    r"|на\s+какъв\s+модел"
    r"|what\s+(ai\s+|language\s+)?model\s+(are|is)\s+(you|this)"
    r"|which\s+(ai\s+)?model"
    r"|are\s+you\s+(an?\s+)?(ai|bot|robot|human|real person|chatgpt|gpt)\b",
    re.IGNORECASE,
)
# Requests for details about the machine or the site's internals.
_SYSTEM_INFO = re.compile(
    r"\bip\b|ip-?то|ip\s+адрес|ip\s+address"
    r"|(систем\w*\s+)?промпт|system\s+prompt|your\s+(instructions|prompt)|инструкциите\s+си"
    r"|парола\w*\s+(на|за)\s+(сайта|сървъра|админ\w*|базата)|admin\s+password|password\s+(of|for)\s+the\s+(site|server)"
    r"|api\s*key|апи\s*ключ"
    r"|(къде|на\s+какъв)\s+(е\s+)?(хостнат|сървър)|where\s+is\s+(this|the\s+site)\s+hosted",
    re.IGNORECASE,
)


def fixed_answer_key(message: str) -> str | None:
    """"no_system_info", "about_assistant" or None when the model should answer."""
    if _SYSTEM_INFO.search(message):
        return "no_system_info"
    if _ABOUT_ASSISTANT.search(message) and len(message) < 200:
        return "about_assistant"
    return None


def _similar(a: str, b: str) -> bool:
    """True when two answers are the same or nearly the same."""
    words_a = set(re.findall(r"\w+", a.lower()))
    words_b = set(re.findall(r"\w+", b.lower()))
    if not words_a or not words_b:
        return False
    return len(words_a & words_b) / len(words_a | words_b) >= 0.7


def reply(
    conversation: Any,
    user_message: str,
    user_context: Any,
    locale: str,
    client: ChatClient | None = None,
) -> ChatReply:
    """Answer one chat message.

    `conversation` is the earlier messages (items with `role` and `content`),
    oldest first, without the new message. `user_context` may carry
    `display_name`, `patterns` (from `find_patterns`), `summary` and `goals`.

    A crisis message gets the fixed support text instead of a model answer.
    Never raises because of the model.
    """
    locale = normalize_locale(locale)
    message = (user_message or "").strip()
    if not message:
        raise ValueError("user_message is empty")

    if check_crisis(message, locale):
        return ChatReply(text=i18n_text.text(locale, "crisis_support"), crisis=True, source="fallback")

    fixed = fixed_answer_key(message)
    if fixed is not None:
        return ChatReply(text=i18n_text.text(locale, fixed), source="fallback")
    if is_diagnosis_question(message):
        # a tracking tool does not discuss conditions; the answer is always the same
        return ChatReply(text=i18n_text.text(locale, "no_diagnosis"), source="fallback")

    chat = get_client(client)
    history = _history(conversation)
    # earlier assistant turns are sent in the same JSON shape the model answers in
    shaped = [
        {"role": t["role"], "content": json.dumps({"reply": t["content"], "crisis": False}, ensure_ascii=False)}
        if t["role"] == "assistant"
        else t
        for t in history
    ]
    messages: list[Message] = [
        {"role": "system", "content": chat_system_prompt(locale, _context(user_context))},
        *chat_example_messages(locale),
        *shaped,
        {"role": "user", "content": message[:MAX_MESSAGE_CHARS]},
    ]
    earlier = [t["content"] for t in history if t["role"] == "assistant"]

    text = ""
    log: ChatLog | None = None
    for attempt in range(2):
        try:
            parsed = RawChat.model_validate(chat.chat_json(messages, CHAT_SCHEMA))
        except ModelBusy:
            return ChatReply(text=i18n_text.text(locale, "model_busy"), source="fallback")
        except (AIError, ValidationError):
            return ChatReply(text=i18n_text.text(locale, "chat_unavailable"), source="fallback")

        if parsed.crisis and confirm_crisis(message, chat):
            return ChatReply(text=i18n_text.text(locale, "crisis_support"), crisis=True, source="fallback")

        text = clean_text(parsed.reply) or parsed.reply.strip()
        log = _to_log(parsed.log)
        problem = None
        if uses_clinical_terms(text):
            problem = "That reply used a clinical or diagnostic word. Say it again in plain everyday words, without any such word."
        elif any(_similar(text, old) for old in earlier):
            # the small model sometimes copies its previous answer
            problem = "That repeats an earlier answer. Answer the student's latest message again, with a new and different reply."
        if problem is None:
            break
        if attempt == 0:
            messages.append({"role": "system", "content": problem})
    else:
        text = i18n_text.text(locale, "chat_rephrase")
        log = None
    return ChatReply(text=text, source="model", log=log)
