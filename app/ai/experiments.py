"""Small, safe self-experiments picked from a fixed list, and honest wording of
their results. No model call: every suggestion was written and checked in advance,
so nothing medical, dietary or extreme can come out.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .keys import normalize_locale
from .schemas import Patterns


class Experiment(BaseModel):
    id: str
    title: str
    description: str  # what to do, concretely
    factor: str  # factor key or "mood" – what the student can watch
    days: int = 7  # how long to try it
    days_per_week: int = Field(ge=1, le=7)
    why: str  # one sentence: which of the student's patterns led to it
    based_on: str  # the same as a key


def _min_sample_days() -> int:
    from app.models.catalog import MIN_SAMPLE_DAYS

    return MIN_SAMPLE_DAYS


class ExperimentResult(BaseModel):
    """Days with the experiment against days without, for one metric."""

    id: str
    metric: str
    n_with: int = Field(ge=0)
    n_without: int = Field(ge=0)
    mean_with: float | None = None
    mean_without: float | None = None
    difference: float | None = None  # mean_with - mean_without
    min_days: int = Field(default_factory=lambda: _min_sample_days())
    enough_data: bool


class ExperimentText(BaseModel):
    text: str
    numbers: list[str]
    enough_data: bool


# id -> (metric, days per week, {locale: (title, action)})
CATALOGUE: dict[str, tuple[str, int, dict[str, tuple[str, str]]]] = {
    "walk_after_school": (
        "stress_level",
        3,
        {
            "bg": ("Разходка след училище", "В дните с много училище излез на 10–15 минути разходка, преди да седнеш за домашните."),
            "en": ("Walk after school", "On busy school days, take a 10–15 minute walk before you start homework."),
        },
    ),
    "screens_off": (
        "sleep_quality",
        5,
        {
            "bg": ("Телефонът – настрана преди сън", "Остави телефона в другия край на стаята 30 минути преди да заспиш."),
            "en": ("Phone away before sleep", "Put your phone across the room 30 minutes before you go to sleep."),
        },
    ),
    "reach_out": (
        "social",
        3,
        {
            "bg": ("Едно съобщение на приятел", "Пиши на един приятел или се видите за малко – дори само „как си?“."),
            "en": ("One message to a friend", "Message one friend or meet up briefly – even just \"how are you?\"."),
        },
    ),
    "breathing_before_homework": (
        "stress_level",
        4,
        {
            "bg": ("Дишане преди домашните", "Преди да започнеш домашните, направи 3 кръга дишане: вдишай за 4, задръж за 4, издишай за 6."),
            "en": ("Breathing before homework", "Before homework, do 3 rounds of breathing: in for 4, hold for 4, out for 6."),
        },
    ),
    "anger_note": (
        "mood",
        3,
        {
            "bg": ("Три реда, когато те е яд", "Когато нещо те ядоса, напиши три реда какво стана, преди да реагираш."),
            "en": ("Three lines when you're angry", "When something makes you angry, write three lines about what happened before you react."),
        },
    ),
    "plan_hard_day": (
        "mood",
        1,
        {
            "bg": ("Подготовка за трудния ден", "Вечерта преди най-трудния си ден в седмицата приготви чантата и си избери едно малко хубаво нещо за следващия ден."),
            "en": ("Get ready for the hard day", "The evening before your hardest weekday, pack your bag and plan one small nice thing for the next day."),
        },
    ),
    "good_thing": (
        "mood",
        5,
        {
            "bg": ("Едно хубаво нещо", "Всяка вечер запиши едно хубаво нещо от деня, колкото и малко да е."),
            "en": ("One good thing", "Every evening, write down one good thing from the day, however small."),
        },
    ),
    "outside_minutes": (
        "mood",
        4,
        {
            "bg": ("10 минути навън", "Прекарай поне 10 минути навън на дневна светлина, например в междучасието или след училище."),
            "en": ("10 minutes outside", "Spend at least 10 minutes outside in daylight, for example at break or after school."),
        },
    ),
}

METRIC_NAMES = {
    "bg": {
        "mood": "настроението",
        "stress_level": "нивото на стрес",
        "sleep_quality": "качеството на съня",
        "social": "времето с хора",
    },
    "en": {
        "mood": "mood",
        "stress_level": "stress level",
        "sleep_quality": "sleep quality",
        "social": "time with people",
    },
}


WHY = {
    "bg": {
        "school": "В записите ти училището се появява често заедно с напрежение.",
        "sleep": "В записите ти често се появяват умора или сънят.",
        "loneliness": "В записите ти често се появява самота или темата за приятелите.",
        "stress": "В записите ти често се появяват стрес или тревога.",
        "anger": "В записите ти често се появява яд.",
        "weekday": "Един ден от седмицата при теб изглежда по-труден от останалите.",
        "low_energy": "В записите ти често се появяват умора или тъга.",
        "low_sleep": "В последните дни си спал средно под 7 часа.",
        "high_load": "В последните дни натоварването в училище е било високо.",
        "low_activity": "В последните дни движението е било малко.",
        "low_social": "В последните дни времето с хора е било малко.",
        "general": "Малък навик, който помага да забелязваш и хубавите неща.",
    },
    "en": {
        "school": "School often shows up in your check-ins together with tension.",
        "sleep": "Tiredness or sleep often shows up in your check-ins.",
        "loneliness": "Loneliness or friends often show up in your check-ins.",
        "stress": "Stress or worry often shows up in your check-ins.",
        "anger": "Anger often shows up in your check-ins.",
        "weekday": "One day of the week looks harder for you than the others.",
        "low_energy": "Tiredness or sadness often shows up in your check-ins.",
        "low_sleep": "Over the last days you slept under 7 hours on average.",
        "high_load": "Over the last days your school load was high.",
        "low_activity": "Over the last days you moved very little.",
        "low_social": "Over the last days you spent little time with people.",
        "general": "A small habit that helps you notice the good things too.",
    },
}


def _factor_picks(factors: Any) -> list[tuple[str, str]]:
    """Experiments suggested by averages of the daily factors, strongest signal first."""
    from .schemas import to_factors

    days = to_factors(factors)
    if not days:
        return []

    def avg(name: str) -> float | None:
        values = [getattr(d, name) for d in days if getattr(d, name) is not None]
        return sum(values) / len(values) if values else None

    picks: list[tuple[str, str]] = []
    sleep = avg("sleep_hours")
    if sleep is not None and sleep < 7:
        picks.append(("screens_off", "low_sleep"))
    load = avg("school_work")
    if load is not None and load >= 4:
        picks.append(("walk_after_school", "high_load"))
    activity = avg("physical_activity")
    if activity is not None and activity < 20:
        picks.append(("outside_minutes", "low_activity"))
    social = avg("social")
    if social is not None and social <= 2:
        picks.append(("reach_out", "low_social"))
    return picks


def _pick_order(patterns: Patterns, factors: Any = None) -> list[tuple[str, str]]:
    """(experiment id, pattern key) in order of fit to the student's patterns."""
    emotions = {e.key for e in patterns.recurring_emotions[:3]}
    triggers = {t.key for t in patterns.recurring_triggers[:3]}
    order: list[tuple[str, str]] = _factor_picks(factors)
    if "school" in triggers:
        order.append(("walk_after_school", "school"))
    if "sleep" in triggers or "tiredness" in emotions:
        order.append(("screens_off", "sleep"))
    if "friends" in triggers or "loneliness" in emotions:
        order.append(("reach_out", "loneliness"))
    if emotions & {"stress", "anxiety", "fear"}:
        order.append(("breathing_before_homework", "stress"))
    if "anger" in emotions:
        order.append(("anger_note", "anger"))
    if patterns.worst_weekday is not None:
        order.append(("plan_hard_day", "weekday"))
    if "tiredness" in emotions or "sadness" in emotions:
        order.append(("outside_minutes", "low_energy"))
    order.append(("good_thing", "general"))
    seen: set[str] = set()
    return [(i, k) for i, k in order if not (i in seen or seen.add(i))]


def suggest_experiments(
    patterns: Any, factors: Any = None, locale: str = "bg", limit: int = 3
) -> list[Experiment]:
    """2 or 3 experiments that fit the student's patterns and daily factors.

    Instant and never fails: every experiment comes from a fixed, checked list.
    Nothing is stored here; the caller saves one only when the student accepts it.
    """
    locale = normalize_locale(locale)
    parsed = patterns if isinstance(patterns, Patterns) else Patterns.model_validate(patterns or {})
    picks = _pick_order(parsed, factors)
    if len(picks) < 2:
        picks.append(("outside_minutes", "general"))
    result = []
    for experiment_id, based_on in picks[: max(2, min(3, limit))]:
        metric, per_week, texts = CATALOGUE[experiment_id]
        title, action = texts[locale]
        result.append(
            Experiment(
                id=experiment_id,
                title=title,
                description=action,
                factor=metric,
                days=7,
                days_per_week=per_week,
                why=WHY[locale][based_on],
                based_on=based_on,
            )
        )
    return result


RESULT_TEXT = {
    "bg": {
        "result": "В {n_with} дни с „{title}“ {metric} е било средно с {diff} {way} в сравнение с {n_without} дни без него. Това е връзка, а не доказателство – в тези дни може да са се променили и други неща.",
        "same": "В {n_with} дни с „{title}“ {metric} е почти същото като в {n_without} дни без него. Засега не се вижда разлика.",
        "not_enough": "Засега има {n_with} дни с „{title}“ и {n_without} без него. За честно сравнение са нужни поне {min} от всеки вид.",
        "higher": "по-високо",
        "lower": "по-ниско",
    },
    "en": {
        "result": "On the {n_with} days with \"{title}\", your {metric} averaged {diff} {way} than on the {n_without} days without it. This is an association, not proof – other things may have changed on those days too.",
        "same": "On the {n_with} days with \"{title}\", your {metric} was about the same as on the {n_without} days without it. No difference shows yet.",
        "not_enough": "So far there are {n_with} days with \"{title}\" and {n_without} without it. A fair comparison needs at least {min} of each.",
        "higher": "higher",
        "lower": "lower",
    },
}


def _num(value: float, locale: str) -> str:
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if locale == "bg" else text


def phrase_experiment_result(result: Any, locale: str) -> ExperimentText:
    """Honest wording of an experiment's result. Instant, no model call."""
    locale = normalize_locale(locale)
    r = result if isinstance(result, ExperimentResult) else ExperimentResult.model_validate(result)
    t = RESULT_TEXT[locale]
    title = CATALOGUE[r.id][2][locale][0] if r.id in CATALOGUE else r.id[:40]
    metric = METRIC_NAMES[locale].get(r.metric, r.metric)
    enough = r.enough_data and r.difference is not None and min(r.n_with, r.n_without) >= r.min_days
    if not enough:
        return ExperimentText(
            text=t["not_enough"].format(n_with=r.n_with, n_without=r.n_without, title=title, min=r.min_days),
            numbers=[str(r.n_with), str(r.n_without), str(r.min_days)],
            enough_data=False,
        )
    if abs(r.difference) < 0.1:
        return ExperimentText(
            text=t["same"].format(n_with=r.n_with, n_without=r.n_without, title=title, metric=metric),
            numbers=[str(r.n_with), str(r.n_without)],
            enough_data=True,
        )
    diff = _num(abs(r.difference), locale)
    text = t["result"].format(
        n_with=r.n_with,
        n_without=r.n_without,
        title=title,
        metric=metric,
        diff=diff,
        way=t["higher"] if r.difference > 0 else t["lower"],
    )
    return ExperimentText(text=text, numbers=[str(r.n_with), diff, str(r.n_without)], enough_data=True)
