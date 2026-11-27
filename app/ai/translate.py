"""Shows the user's own text in the page language.

A Bulgarian entry in the English interface (or an English one in the Bulgarian
interface) is translated by the local model. Which language a text is in is a
plain script check, done before any model call, so text that is already in the
page language never reaches the model. Nothing is stored in the database: a small
in-process cache keeps recent translations, and entry text is never logged.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from collections import OrderedDict

from .keys import normalize_locale
from .ollama import ChatClient, ModelBadOutput, get_client

CYRILLIC = re.compile(r"[Ѐ-ӿ]")
LATIN = re.compile(r"[A-Za-z]")
# One model call carries at most this many characters, so the answer fits the
# model's answer limit; longer texts are split at sentence ends.
MAX_CHARS = 900
CACHE_SIZE = 2000
LANGUAGE_NAMES = {"bg": "Bulgarian", "en": "English"}

SCHEMA = {
    "type": "object",
    "properties": {"translations": {"type": "array", "items": {"type": "string"}}},
    "required": ["translations"],
}

_cache: OrderedDict[str, str] = OrderedDict()
_cache_lock = threading.Lock()


def language_of(text: str) -> str | None:
    """"bg" or "en" by the letters used, or None when there are too few letters to tell."""
    cyrillic = len(CYRILLIC.findall(text))
    latin = len(LATIN.findall(text))
    if cyrillic + latin < 3:
        return None
    return "bg" if cyrillic >= latin else "en"


def needs_translation(text: str, target: str) -> bool:
    language = language_of(text)
    return language is not None and language != normalize_locale(target)


def _key(text: str, target: str) -> str:
    return hashlib.sha256(f"{target}\0{text}".encode()).hexdigest()


def _cached(text: str, target: str) -> str | None:
    with _cache_lock:
        key = _key(text, target)
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    return None


def _remember(text: str, target: str, translation: str) -> None:
    with _cache_lock:
        _cache[_key(text, target)] = translation
        _cache.move_to_end(_key(text, target))
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _pieces(text: str) -> list[str]:
    """The text in parts of at most MAX_CHARS, cut after a sentence where possible."""
    if len(text) <= MAX_CHARS:
        return [text]
    parts, current = [], ""
    for sentence in re.split(r"(?<=[.!?…])\s+", text):
        while len(sentence) > MAX_CHARS:  # one very long sentence: hard cut
            if current:
                parts.append(current)
                current = ""
            parts.append(sentence[:MAX_CHARS])
            sentence = sentence[MAX_CHARS:]
        if current and len(current) + 1 + len(sentence) > MAX_CHARS:
            parts.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        parts.append(current)
    return parts


def _ask(client: ChatClient, texts: list[str], target: str) -> list[str]:
    language = LANGUAGE_NAMES[target]
    messages = [
        {
            "role": "system",
            "content": (
                f"You translate short personal diary texts by young people into {language}. "
                "Translate every item faithfully and naturally: keep the meaning, the tone, the first "
                "person, names and emojis. Do not add, explain, soften or leave out anything. "
                'Answer as JSON {"translations": [...]} with exactly one translation per item, '
                "in the same order."
            ),
        },
        {"role": "user", "content": json.dumps({"items": texts}, ensure_ascii=False)},
    ]
    answer = client.chat_json(messages, SCHEMA)
    out = answer.get("translations") if isinstance(answer, dict) else None
    if not isinstance(out, list) or len(out) != len(texts) or not all(isinstance(t, str) and t.strip() for t in out):
        raise ModelBadOutput("the translation did not match the items")
    return [t.strip() for t in out]


def translate_texts(texts: list[str], target: str, client: ChatClient | None = None) -> list[str]:
    """Each text in the target language. Texts already in it come back unchanged.

    Raises AIError when the model is needed and fails; nothing half-done is cached.
    """
    target = normalize_locale(target)
    result = list(texts)
    todo: list[tuple[int, list[str]]] = []
    for index, text in enumerate(texts):
        if not needs_translation(text, target):
            continue
        hit = _cached(text, target)
        if hit is not None:
            result[index] = hit
        else:
            todo.append((index, _pieces(text)))
    if not todo:
        return result

    model = get_client(client)
    # pack the parts into as few calls as the size limit allows
    flat = [(index, n, piece) for index, pieces in todo for n, piece in enumerate(pieces)]
    done: dict[tuple[int, int], str] = {}
    batch: list[tuple[int, int, str]] = []
    size = 0
    for item in flat + [None]:
        if item is None or (batch and size + len(item[2]) > MAX_CHARS):
            if batch:
                for (index, n, _), translated in zip(batch, _ask(model, [p for _, _, p in batch], target)):
                    done[(index, n)] = translated
            batch, size = [], 0
        if item is not None:
            batch.append(item)
            size += len(item[2])

    for index, pieces in todo:
        translated = " ".join(done[(index, n)] for n in range(len(pieces)))
        _remember(texts[index], target, translated)
        result[index] = translated
    return result
