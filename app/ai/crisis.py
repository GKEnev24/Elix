"""Keyword check for self-harm, suicidal thoughts and someone hurting the writer,
in Bulgarian and English.

Runs before the model and does not depend on it. Used for analysed text, mood notes
and chat messages.

Each user can add their own phrases in the safety plan:
- warning phrases always count as a crisis;
- safe phrases are cut out of the text before the check, so an everyday expression the
  user often writes (for example "ме бие на шах") does not show the help card. Every
  other crisis phrase in the same text is still found.
The web app sets them for the signed-in user with `personal_words`.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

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


# A safe phrase must add real words around a crisis phrase: "ме бие" alone would turn
# the check off, "ме бие на шах" does not.
MIN_EXTRA_LETTERS = 3

Words = tuple[tuple[str, ...], tuple[str, ...]]  # (safe, warning), normalized
_personal: ContextVar[Words | Callable[[], Words] | None] = ContextVar("crisis_words", default=None)


def _clean_list(phrases) -> tuple[str, ...]:
    out = []
    for phrase in phrases or ():
        p = _normalize(str(phrase)).strip()
        if p and p not in out:
            out.append(p)
    # longest first, so a longer safe phrase is cut before a shorter one inside it
    return tuple(sorted(out, key=len, reverse=True))


def _words() -> Words:
    value = _personal.get()
    if value is None:
        return (), ()
    if callable(value):  # loaded on first use, then kept for the rest of the request
        value = value()
        value = (_clean_list(value[0]), _clean_list(value[1]))
        _personal.set(value)
    return value


@contextmanager
def personal_words(safe=(), warning=(), loader: Callable[[], tuple] | None = None) -> Iterator[None]:
    """Use one user's safe and warning phrases for the checks inside the block.

    Pass the lists, or `loader`, which returns (safe, warning) and is called only if a
    check actually runs.
    """
    token = _personal.set(loader if loader is not None else (_clean_list(safe), _clean_list(warning)))
    try:
        yield
    finally:
        _personal.reset(token)


def set_personal_words(loader: Callable[[], tuple] | None):
    """Like `personal_words`, for code that cannot use a `with` block (a request hook).
    Returns a token for `reset_personal_words`."""
    return _personal.set(loader)


def reset_personal_words(token) -> None:
    _personal.reset(token)


def safe_phrase_problem(phrase: str) -> str | None:
    """Why a safe phrase cannot be used, or None. Only one reason: it is (almost) only a
    crisis phrase, so it would hide real messages."""
    p = _normalize(phrase).strip()
    rest = p
    for crisis in _PHRASES:
        rest = rest.replace(crisis, " ")
    if p != rest and sum(ch.isalpha() for ch in rest) < MIN_EXTRA_LETTERS:
        return "only_crisis_phrase"
    return None


def strip_safe(text: str | None) -> str:
    """The text with the user's safe phrases cut out (lowercased and normalized)."""
    normalized = _normalize(text or "")
    for phrase in _words()[0]:
        normalized = normalized.replace(phrase, " ")
    return normalized


def has_safe_phrase(text: str | None) -> bool:
    normalized = _normalize(text or "")
    return any(phrase in normalized for phrase in _words()[0])


def check_crisis(text: str | None, locale: str | None = None) -> bool:
    """True when the text contains a crisis phrase or one of the user's warning phrases.

    The user's safe phrases are cut out first. Both languages are always checked,
    because people mix them; `locale` is accepted so callers can pass what they have.
    """
    if not text:
        return False
    safe, warning = _words()
    normalized = _normalize(text)
    if any(phrase in normalized for phrase in warning):
        return True
    for phrase in safe:
        normalized = normalized.replace(phrase, " ")
    return any(phrase in normalized for phrase in _PHRASES)
