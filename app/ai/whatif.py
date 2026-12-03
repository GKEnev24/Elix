""""What would happen if…?": a practice simulator for hard situations.

The situations and their answers are written in advance (app/i18n/*/whatif.json),
so the feature works without the model. With AI consent the local model looks at
the chosen reaction (or the user's own words) and writes a short, personal
analysis: the thoughts and feelings behind it, what may follow, and a healthier
way. Nothing is stored, and the user's text is never logged.
"""

from __future__ import annotations

import json
from typing import Any

from app.i18n import load_messages

from .analyze import clean_text
from .chat import uses_clinical_terms
from .crisis import check_crisis
from .keys import EMOTION_KEYS, normalize_locale
from .ollama import ChatClient, ModelBadOutput, get_client

MAX_OWN_CHARS = 300
MAX_FIELD_CHARS = 320
LANGUAGE_NAMES = {"bg": "Bulgarian", "en": "English"}

SCHEMA = {
    "type": "object",
    "properties": {
        "thought": {"type": "string"},
        "emotions": {"type": "array", "items": {"type": "string", "enum": list(EMOTION_KEYS)}},
        "consequences": {"type": "string"},
        "healthier": {"type": "string"},
    },
    "required": ["thought", "emotions", "consequences", "healthier"],
}


class UnknownScenario(ValueError):
    pass


def scenarios(locale: str) -> list[dict[str, Any]]:
    return load_messages(normalize_locale(locale))["whatif"]["scenarios"]


def find(locale: str, scenario_key: str, option_key: str | None) -> tuple[dict, dict | None]:
    scenario = next((s for s in scenarios(locale) if s["key"] == scenario_key), None)
    if scenario is None:
        raise UnknownScenario(scenario_key)
    option = None
    if option_key is not None:
        option = next((o for o in scenario["options"] if o["key"] == option_key), None)
        if option is None:
            raise UnknownScenario(option_key)
    return scenario, option


def prepared(locale: str, scenario: dict, option: dict | None) -> dict[str, Any]:
    """The answer written in advance: for a listed reaction, or general for the user's own words."""
    if option is not None:
        return {"thought": option["thought"], "emotions": option["emotions"],
                "consequences": option["consequences"], "healthier": option["healthier"],
                "style": option["style"], "source": "prepared"}
    generic = load_messages(normalize_locale(locale))["whatif"]["ownGeneric"]
    return {"thought": generic["thought"], "emotions": [], "consequences": generic["consequences"],
            "healthier": generic["healthier"], "style": None, "source": "prepared"}


def _messages(locale: str, scenario: dict, reaction: str) -> list[dict[str, str]]:
    language = LANGUAGE_NAMES[locale]
    return [
        {
            "role": "system",
            "content": (
                "You help a teenager practise hard everyday situations. You are warm, short and concrete, "
                f"and you answer in {language}. You never diagnose and never use clinical words. "
                "Given the situation and the reaction the teenager chose, write: "
                "thought – the likely thought and need behind the reaction, in one or two sentences; "
                "emotions – one to three feelings behind it, from the allowed list; "
                "consequences – what may realistically follow, in one or two sentences, without scaring; "
                "healthier – one small, practical and kinder way to handle it, in one or two sentences. "
                "If the situation involves bullying or danger, the healthier way includes telling a trusted adult."
            ),
        },
        {"role": "user", "content": json.dumps({"situation": scenario["situation"], "reaction": reaction}, ensure_ascii=False)},
    ]


def _short(value: Any) -> str:
    text = clean_text(str(value or "")).strip()
    return text[:MAX_FIELD_CHARS].rstrip()


def analyse(locale: str, scenario: dict, option: dict | None, own: str | None,
            client: ChatClient | None = None) -> dict[str, Any]:
    """The model's analysis of the chosen reaction. Raises AIError when it gave nothing usable."""
    locale = normalize_locale(locale)
    reaction = option["text"] if option is not None else (own or "")[:MAX_OWN_CHARS]
    answer = get_client(client).chat_json(_messages(locale, scenario, reaction), SCHEMA)
    if not isinstance(answer, dict):
        raise ModelBadOutput("the analysis was not an object")
    result = {
        "thought": _short(answer.get("thought")),
        "emotions": [e for e in answer.get("emotions") or [] if e in EMOTION_KEYS][:3],
        "consequences": _short(answer.get("consequences")),
        "healthier": _short(answer.get("healthier")),
    }
    if not all(result[k] for k in ("thought", "consequences", "healthier")):
        raise ModelBadOutput("the analysis missed a part")
    if any(uses_clinical_terms(result[k]) for k in ("thought", "consequences", "healthier")):
        raise ModelBadOutput("the analysis used a clinical word")
    return {**result, "style": option["style"] if option is not None else None, "source": "ai"}


def is_crisis(own: str | None) -> bool:
    return bool(own) and check_crisis(own)
