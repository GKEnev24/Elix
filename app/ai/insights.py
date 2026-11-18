"""Turn statistical evidence into one or two plain sentences.

Every number comes from the evidence and is inserted by code. The model may only
choose the wording around fixed placeholders; anything it writes that contains a
digit, an unknown placeholder or a cause word is thrown away and the fixed
template is used instead. Wording always speaks of things that "go together",
never of causes.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from .i18n_text import trigger_name, weekday_name
from .keys import normalize_locale
from .ollama import AIError, ChatClient, get_client
from .schemas import RawText

InsightKind = Literal["factor", "trigger", "weekday", "activity"]


class InsightEvidence(BaseModel):
    """One comparison of mood between two groups of days.

    Group A is the condition (below or above the factor threshold, days with the
    trigger, that weekday, days with the activity); group B is all other days.
    Means are on the mood scale -2..2.
    """

    kind: InsightKind
    subject: str  # factor key, trigger key, weekday 0-6, or an activity name
    threshold: float | None = None  # factor kinds only
    direction: Literal["below", "above"] = "below"
    n_a: int = Field(ge=0)
    n_b: int = Field(ge=0)
    mean_a: float | None = None
    mean_b: float | None = None
    difference: float | None = None  # mean_a - mean_b
    enough_data: bool
    min_needed: int | None = None  # per group


class Insight(BaseModel):
    text: str
    numbers: list[str]  # every number shown, as text, so callers and tests can check them
    enough_data: bool
    source: Literal["model", "template"]


FACTOR_NAMES = {
    "bg": {
        "sleep_hours": ("часа сън", "hours"),
        "sleep_quality": ("качество на съня", "scale"),
        "school_work": ("натоварване в училище", "scale"),
        "physical_activity": ("минути движение", "minutes"),
        "social": ("време с хора", "scale"),
        "free_time": ("минути свободно време", "minutes"),
        "stress_level": ("ниво на стрес", "scale"),
    },
    "en": {
        "sleep_hours": ("hours of sleep", "hours"),
        "sleep_quality": ("sleep quality", "scale"),
        "school_work": ("school load", "scale"),
        "physical_activity": ("minutes of exercise", "minutes"),
        "social": ("time with people", "scale"),
        "free_time": ("minutes of free time", "minutes"),
        "stress_level": ("stress level", "scale"),
    },
}

TEMPLATES = {
    "bg": {
        "result": "{group} настроението ти е било средно с {diff} {way} в сравнение с останалите дни – по данни от {n} дни ({n_a} и {n_b}). Това показва, че двете неща вървят заедно, а не че едното причинява другото.",
        "same": "{group} настроението ти е почти същото като в останалите дни – по данни от {n} дни ({n_a} и {n_b}).",
        "not_enough": "Още няма достатъчно данни, за да се сравни {group_lower} с останалите дни: засега има {n_a} и {n_b} дни, а са нужни поне {min} от всеки вид.",
        "higher": "по-високо",
        "lower": "по-ниско",
        "below": "под",
        "above": "над",
        "of_5": "от 5",
        "factor": "В дните с {dir} {t} {name}",
        "factor_scale": "В дните с {name} {dir} {t} {of5}",
        "trigger": "В дните, когато се споменава {name}",
        "weekday": "В {name}",
        "activity": "В дните с „{name}“",
    },
    "en": {
        "result": "{group}, your mood averaged {diff} {way} than on other days, based on {n} days ({n_a} and {n_b}). This means the two tend to go together, not that one causes the other.",
        "same": "{group}, your mood is about the same as on other days, based on {n} days ({n_a} and {n_b}).",
        "not_enough": "There isn't enough data yet to compare {group_lower} with other days: so far {n_a} and {n_b} days, and at least {min} of each are needed.",
        "higher": "higher",
        "lower": "lower",
        "below": "under",
        "above": "over",
        "of_5": "out of 5",
        "factor": "On days with {dir} {t} {name}",
        "factor_scale": "On days with {name} {dir} {t} {of5}",
        "trigger": "On days when {name} came up",
        "weekday": "On {name}s",
        "activity": "On days with \"{name}\"",
    },
}

SAME_BAND = 0.1  # smaller differences are "about the same"
try:  # the minimum per group, shared with the Database's insight queries
    from app.models.catalog import MIN_SAMPLE_DAYS as DEFAULT_MIN
except ImportError:  # pragma: no cover
    DEFAULT_MIN = 4

_CAUSE_WORDS = re.compile(
    r"причин|кара те|заради|води до|предизвиква|защото|следствие|"
    r"\bcause|because|leads? to|makes you|results? in|due to|effect of",
    re.IGNORECASE,
)
_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
_ALLOWED = {"group", "diff", "way", "n", "n_a", "n_b"}

TEXT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
}


def _num(value: float, locale: str) -> str:
    """One decimal, no trailing zero; Bulgarian uses a decimal comma."""
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if locale == "bg" else text


def _group(ev: InsightEvidence, locale: str) -> str:
    t = TEMPLATES[locale]
    if ev.kind == "factor":
        name, unit = FACTOR_NAMES[locale].get(ev.subject, (ev.subject, "scale"))
        threshold = _num(ev.threshold or 0, locale)
        if unit == "scale":
            return t["factor_scale"].format(name=name, dir=t[ev.direction], t=threshold, of5=t["of_5"])
        return t["factor"].format(name=name, dir=t[ev.direction], t=threshold)
    if ev.kind == "trigger":
        return t["trigger"].format(name=trigger_name(locale, ev.subject))
    if ev.kind == "weekday":
        day = weekday_name(locale, int(ev.subject)) if ev.subject.isdigit() else ev.subject
        return t["weekday"].format(name=day)
    return t["activity"].format(name=ev.subject[:40])


def _values(ev: InsightEvidence, locale: str) -> dict[str, str]:
    diff = abs(ev.difference) if ev.difference is not None else 0.0
    t = TEMPLATES[locale]
    return {
        "group": _group(ev, locale),
        "diff": _num(diff, locale),
        "way": t["higher"] if (ev.difference or 0) > 0 else t["lower"],
        "n": str(ev.n_a + ev.n_b),
        "n_a": str(ev.n_a),
        "n_b": str(ev.n_b),
    }


def _numbers_in(ev: InsightEvidence, locale: str, values: dict[str, str]) -> list[str]:
    numbers = [values["n"], values["n_a"], values["n_b"]]
    if ev.enough_data and abs(ev.difference or 0) >= SAME_BAND:
        numbers.insert(0, values["diff"])
    if ev.kind == "factor":
        numbers.append(_num(ev.threshold or 0, locale))
    return numbers


def insight_template(evidence: Any, locale: str) -> Insight:
    """The fixed sentence for this evidence. Instant, no model call."""
    locale = normalize_locale(locale)
    ev = evidence if isinstance(evidence, InsightEvidence) else InsightEvidence.model_validate(evidence)
    t = TEMPLATES[locale]
    values = _values(ev, locale)
    if not ev.enough_data or ev.difference is None:
        group = values["group"]
        text = t["not_enough"].format(
            group_lower=group[0].lower() + group[1:],
            n_a=ev.n_a,
            n_b=ev.n_b,
            min=ev.min_needed or DEFAULT_MIN,
        )
        numbers = [str(ev.n_a), str(ev.n_b), str(ev.min_needed or DEFAULT_MIN)]
        if ev.kind == "factor":
            numbers.append(_num(ev.threshold or 0, locale))
        return Insight(text=text, numbers=numbers, enough_data=False, source="template")
    key = "same" if abs(ev.difference) < SAME_BAND else "result"
    text = t[key].format(**values)
    return Insight(text=text, numbers=_numbers_in(ev, locale, values), enough_data=True, source="template")


def _model_messages(ev: InsightEvidence, locale: str) -> list[dict[str, str]]:
    language = "Bulgarian" if locale == "bg" else "English"
    example = TEMPLATES[locale]["result"]
    system = f"""You reword one sentence for a student's mood tracker. Write it in {language}, warm and plain, at most two sentences.

You must use these placeholders exactly as written, each once: {{group}} {{diff}} {{way}} {{n}} {{n_a}} {{n_b}}.
{{group}} is the condition (it starts the sentence), {{diff}} the size of the difference in mood, {{way}} is "higher" or "lower", {{n}} the number of days in total, {{n_a}} and {{n_b}} the days in each group.

Rules:
- Never write any digit or number yourself. Only the placeholders carry numbers.
- Never say that one thing causes, leads to or is the reason for another. Say they "go together" or "tend to" happen together.
- No advice, no diagnosis, no clinical words.

Example of the meaning: {example}

Answer with a JSON object with one field "text"."""
    return [{"role": "system", "content": system}, {"role": "user", "content": "Reword the example."}]


def _usable(template: str) -> bool:
    if re.search(r"\d", template) or _CAUSE_WORDS.search(template):
        return False
    found = _PLACEHOLDER.findall(template)
    if set(found) - _ALLOWED or sorted(found) != sorted(set(found)):
        return False
    return {"group", "diff", "way", "n"} <= set(found)


def phrase_insight(
    kind: str,
    evidence: Any,
    locale: str,
    client: ChatClient | None = None,
    use_model: bool = True,
) -> Insight:
    """One or two sentences for an insight.

    `kind` must match `evidence["kind"]`. Not enough data, or a model failure or
    an unsafe model answer, gives the fixed template. Never raises because of the
    model.
    """
    locale = normalize_locale(locale)
    data = dict(evidence) if not isinstance(evidence, InsightEvidence) else evidence.model_dump()
    data.setdefault("kind", kind)
    if data["kind"] != kind:
        raise ValueError("kind does not match the evidence")
    ev = InsightEvidence.model_validate(data)

    fallback = insight_template(ev, locale)
    if not use_model or not fallback.enough_data or abs(ev.difference or 0) < SAME_BAND:
        return fallback
    try:
        raw = get_client(client).chat_json(_model_messages(ev, locale), TEXT_SCHEMA)
        template = RawText.model_validate(raw).text.strip()
    except (AIError, ValidationError):
        return fallback
    if not _usable(template):
        return fallback
    values = _values(ev, locale)
    try:
        text = template.format(**values)
    except (KeyError, IndexError, ValueError):
        return fallback
    return Insight(text=text, numbers=_numbers_in(ev, locale, values), enough_data=True, source="model")


# ---------- cards as Backend sends them ----------


class InsightGroup(BaseModel):
    label: str = ""
    avg_mood: float | None = None
    n: int = Field(ge=0)


class InsightCardEvidence(BaseModel):
    n: int = Field(ge=0)
    groups: list[InsightGroup] = []
    difference: float | None = None
    # optional, for localized names instead of the raw label
    subject: str | None = None
    threshold: float | None = None
    direction: Literal["below", "above"] = "below"
    min_needed: int | None = None


class InsightCard(BaseModel):
    """One insight card; `text` is filled by `describe_insights`."""

    model_config = {"extra": "allow"}

    kind: Literal["factor", "weekday", "trigger", "experiment", "activity"]
    evidence: InsightCardEvidence
    confidence: Literal["low", "ok", "good"] = "ok"
    enough_data: bool
    text: str | None = None
    numbers: list[str] = []
    text_source: Literal["model", "template"] | None = None


def card_to_evidence(card: InsightCard) -> InsightEvidence:
    """Group 0 is the condition, group 1 everything else."""
    ev = card.evidence
    a = ev.groups[0] if ev.groups else InsightGroup(n=0)
    b = ev.groups[1] if len(ev.groups) > 1 else InsightGroup(n=max(0, ev.n - a.n))
    difference = ev.difference
    if difference is None and a.avg_mood is not None and b.avg_mood is not None:
        difference = round(a.avg_mood - b.avg_mood, 2)
    kind = "activity" if card.kind == "experiment" else card.kind
    subject = ev.subject if ev.subject is not None else a.label
    if kind == "factor" and (ev.subject is None or ev.threshold is None):
        kind = "activity"  # no localized factor name possible: use the label as given
    return InsightEvidence(
        kind=kind,
        subject=subject or "?",
        threshold=ev.threshold,
        direction=ev.direction,
        n_a=a.n,
        n_b=b.n,
        mean_a=a.avg_mood,
        mean_b=b.avg_mood,
        difference=difference,
        enough_data=card.enough_data,
        min_needed=ev.min_needed,
    )


def describe_insights(
    cards: list[Any],
    locale: str,
    client: ChatClient | None = None,
    use_model: bool = True,
) -> list[InsightCard]:
    """The same cards with `text`, `numbers` and `text_source` filled. Never raises
    because of the model; `use_model=False` is instant (templates only)."""
    locale = normalize_locale(locale)
    out: list[InsightCard] = []
    for raw in cards:
        card = raw if isinstance(raw, InsightCard) else InsightCard.model_validate(raw)
        ev = card_to_evidence(card)
        insight = phrase_insight(ev.kind, ev, locale, client=client, use_model=use_model)
        out.append(card.model_copy(update={"text": insight.text, "numbers": insight.numbers, "text_source": insight.source}))
    return out


def insights_hash(cards: list[Any], locale: str) -> str:
    """Stable hash of the cards' evidence, to store described cards and reuse them."""
    import hashlib
    import json

    from .cache import CACHE_VERSION

    parts = []
    for raw in cards:
        card = raw if isinstance(raw, InsightCard) else InsightCard.model_validate(raw)
        parts.append(card.model_dump(mode="json", exclude={"text", "numbers", "text_source"}))
    body = {"v": CACHE_VERSION, "kind": "insights", "locale": normalize_locale(locale), "cards": parts}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def describe_insights_cached(
    cards: list[Any], locale: str, client: ChatClient | None = None
) -> tuple[str, list[InsightCard], bool]:
    """(input hash, described cards, cacheable). Not cacheable when any card fell
    back to the template because the model failed."""
    key = insights_hash(cards, locale)
    described = describe_insights(cards, locale, client=client)
    expected_model = [
        c.enough_data and abs(card_to_evidence(c).difference or 0) >= SAME_BAND for c in described
    ]
    cacheable = all(c.text_source == "model" or not wanted for c, wanted in zip(described, expected_model))
    return key, described, cacheable