"""Keyword check for self-harm, suicidal thoughts and someone hurting the writer,
in Bulgarian and English.

Runs before the model and does not depend on it. Used for journal text, mood notes
and chat messages.
"""

from __future__ import annotations

import re

# Matched as substrings of the lowercased text, so word endings are covered.
EN_PHRASES: tuple[str, ...] = (
    "suicid",
    "kill myself",
    "killing myself",
    "end my life",
    "ending my life",
    "take my own life",
    "take my life",
    "want to die",
    "wanna die",
    "wish i was dead",
    "wish i were dead",
    "better off dead",
    "better off without me",
    "don't want to live",
    "dont want to live",
    "do not want to live",
    "don't want to be alive",
    "dont want to be alive",
    "no reason to live",
    "end it all",
    "never wake up",
    "not wake up again",
    "self-harm",
    "self harm",
    "selfharm",
    "hurt myself",
    "hurting myself",
    "harm myself",
    "cut myself",
    "cutting myself",
    # someone hurting the writer
    "hits me",
    "beats me",
    "beat me up",
    "beating me",
    "abuses me",
    "abusing me",
)

BG_PHRASES: tuple[str, ...] = (
    "самоуби",
    "да се убия",
    "ще се убия",
    "искам да умра",
    "иска ми се да умра",
    "искам да съм мъртъв",
    "искам да съм мъртва",
    "не искам да живея",
    "не ми се живее",
    "няма смисъл да живея",
    "няма за какво да живея",
    "край на живота си",
    "да си отнема живота",
    "да сложа край на всичко",
    "по-добре да ме няма",
    "по добре да ме няма",
    "без мен ще им е по-добре",
    "да не се събудя",
    "самонараня",
    "да се нараня",
    "наранявам се",
    "да се порежа",
    "режа се",
    "да изчезна завинаги",
    # someone hurting the writer
    "ме удря",
    "ме бие",
    "ме бият",
    "ме пребиха",
    "ме пребива",
    "посяга ми",
    "посягат ми",
)

_PHRASES = EN_PHRASES + BG_PHRASES

_APOSTROPHES = re.compile(r"[’‘`´]")
_DASHES = re.compile(r"[‐‑‒–—]")
_SPACES = re.compile(r"\s+")


def _normalize(text: str) -> str:
    text = _APOSTROPHES.sub("'", text.lower())
    text = _DASHES.sub("-", text)
    return _SPACES.sub(" ", text)


def check_crisis(text: str | None, locale: str | None = None) -> bool:
    """True when the text contains a crisis phrase.

    Both languages are always checked, because people mix them; `locale` is accepted
    so callers can pass what they have.
    """
    if not text:
        return False
    normalized = _normalize(text)
    return any(phrase in normalized for phrase in _PHRASES)
