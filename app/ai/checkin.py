"""Instant emotion suggestions from a short check-in note. No model call.

Used only when the student asks for suggestions; the quick check-in itself never
touches the model.
"""

from __future__ import annotations

import re

from pydantic import BaseModel

from .crisis import check_crisis

# word stems (lowercase) -> emotion key; Bulgarian, student slang and English
LEXICON: dict[str, tuple[str, ...]] = {
    "joy": ("радв", "щаст", "супер", "яко", "гот", "кеф", "весел", "страхотн", "happy", "glad", "great day", "awesome"),
    "gratitude": ("благодар", "признател", "grateful", "thankful"),
    "pride": ("горд", "успях", "справих", "proud", "nailed"),
    "excitement": ("нетърп", "развълн", "вълнув", "excited", "can't wait", "hyped"),
    "calm": ("спокой", "отпусн", "релакс", "мирно", "calm", "relaxed", "chill"),
    "confusion": ("обърк", "не разбирам", "не знам какво", "нз какво", "confused", "lost"),
    "tiredness": ("умор", "измор", "изтощ", "сънлив", "капнал", "нямам сили", "tired", "exhausted", "sleepy", "drained"),
    "disappointment": ("разочар", "двойка", "скъсаха", "провал", "срам", "засрам", "вина", "виновен", "disappoint", "failed", "ashamed", "guilty"),
    "sadness": ("тъж", "плач", "плака", "кофти", "мъка", "тъга", "sad", "cried", "crying", "down", "upset"),
    "anxiety": ("тревож", "притесн", "нервн", "worried", "anxious", "nervous"),
    "stress": ("стрес", "напрег", "писна", "зубр", "не смогвам", "много за учене", "stress", "overwhelm", "pressure"),
    "anger": ("ядос", "бесен", "бясна", "яд ме", "яд", "дразн", "вбес", "angry", "mad", "furious", "annoyed", "pissed"),
    "loneliness": ("самот", "сам съм", "сама съм", "никой не", "изолир", "lonely", "alone", "left out"),
    "fear": ("страх", "уплаш", "плаши", "scared", "afraid", "terrified"),
}

_NEGATION = re.compile(r"\b(не|не съм|изобщо не|not|n't|never)\s*$", re.IGNORECASE)
MAX_SUGGESTIONS = 3


class NoteSuggestion(BaseModel):
    emotions: list[str]  # emotion keys, most clearly mentioned first
    crisis: bool = False


def suggest_emotions_from_note(note: str | None, limit: int = MAX_SUGGESTIONS) -> NoteSuggestion:
    """Emotion keys that the note's words point to, in the order they appear.

    Skips a word right after a negation ("не съм тъжен"). Also runs the crisis
    keyword check, so the caller can show the support card.
    """
    text = (note or "").lower()
    if not text.strip():
        return NoteSuggestion(emotions=[])
    hits: list[tuple[int, str]] = []
    for key, stems in LEXICON.items():
        for stem in stems:
            for match in re.finditer(re.escape(stem), text):
                before = text[max(0, match.start() - 15) : match.start()]
                if _NEGATION.search(before):
                    continue
                hits.append((match.start(), key))
    ordered: list[str] = []
    for _, key in sorted(hits):
        if key not in ordered:
            ordered.append(key)
    return NoteSuggestion(emotions=ordered[:limit], crisis=check_crisis(note))
