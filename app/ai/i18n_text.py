"""Fixed BG and EN texts used when the model must not or cannot write the answer."""

from __future__ import annotations

from .keys import normalize_locale

LANGUAGE_NAME = {"bg": "Bulgarian", "en": "English"}

EMOTION_NAMES = {
    "bg": {
        "joy": "радост",
        "gratitude": "благодарност",
        "pride": "гордост",
        "excitement": "вълнение",
        "calm": "спокойствие",
        "confusion": "объркване",
        "tiredness": "умора",
        "disappointment": "разочарование",
        "sadness": "тъга",
        "anxiety": "тревога",
        "stress": "стрес",
        "anger": "яд",
        "loneliness": "самота",
        "fear": "страх",
    },
    "en": {
        "joy": "joy",
        "gratitude": "gratitude",
        "pride": "pride",
        "excitement": "excitement",
        "calm": "calm",
        "confusion": "confusion",
        "tiredness": "tiredness",
        "disappointment": "disappointment",
        "sadness": "sadness",
        "anxiety": "anxiety",
        "stress": "stress",
        "anger": "anger",
        "loneliness": "loneliness",
        "fear": "fear",
    },
}

TRIGGER_NAMES = {
    "bg": {
        "school": "училището",
        "family": "семейството",
        "friends": "приятелите",
        "relationships": "връзките",
        "health": "здравето",
        "sleep": "съня",
        "self": "отношението към себе си",
        "future": "бъдещето",
        "work": "работата",
        "other": "други неща",
    },
    "en": {
        "school": "school",
        "family": "family",
        "friends": "friends",
        "relationships": "relationships",
        "health": "health",
        "sleep": "sleep",
        "self": "how you see yourself",
        "future": "the future",
        "work": "work",
        "other": "other things",
    },
}

WEEKDAY_NAMES = {
    "bg": ["понеделник", "вторник", "сряда", "четвъртък", "петък", "събота", "неделя"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}

_TEXT = {
    "bg": {
        "disclaimer": "Това е възможно тълкуване, а не диагноза. Elix не замества психолог.",
        "crisis_reflection": (
            "Това, което споделяш, звучи много тежко и е важно, че го изрече. "
            "Не е нужно да носиш това сам."
        ),
        "crisis_support": (
            "Това, което споделяш, звучи много тежко и се радвам, че го написа. "
            "Не си сам и не е нужно да се справяш сам с това. "
            "Моля те, говори още днес с възрастен, на когото имаш доверие – родител, учител или училищен психолог. "
            "Можеш да се обадиш и на Националната телефонна линия за деца 116 111 – безплатна е и работи денонощно. "
            "Ако си в непосредствена опасност, обади се на 112."
        ),
        "crisis_step_talk": "Говори още днес с възрастен, на когото имаш доверие.",
        "crisis_step_call": "Обади се на 116 111 – безплатно и по всяко време.",
        "chat_unavailable": (
            "В момента не мога да отговоря. Опитай пак след малко – а дотогава можеш да запишеш "
            "мислите си в дневника."
        ),
        "model_busy": "В момента има много заявки. Опитай пак след минута.",
        "about_assistant": (
            "Аз съм асистентът в Elix – компютърна програма, а не човек и не психолог. "
            "Работя само на този компютър и не споделям технически подробности за себе си. "
            "Тук съм, за да ти помогна да разбереш чувствата си – как мина денят ти?"
        ),
        "no_system_info": (
            "С това не мога да помогна – не споделям технически подробности за сайта или компютъра. "
            "Ако искаш, разкажи ми как си днес."
        ),
        "chat_rephrase": "Разкажи ми малко повече – какво ти е наум в момента?",
        "no_diagnosis": (
            "Аз съм инструмент за проследяване на настроението и не мога да кажа дали имаш някакво състояние – "
            "това може да прецени само специалист, например училищният психолог или лекар. "
            "Мога обаче да ти покажа какво е записано в дневника ти."
        ),
        "no_entries_week": "Тази седмица още няма записи. Напиши няколко реда, за да видиш обобщение.",
        "no_entries_month": "Този месец още няма записи. Напиши няколко реда, за да видиш обобщение.",
        "no_previous": "Това е първият ти запис, затова още няма с какво да го сравним.",
        "summary_week": "През седмицата има {count} записа.",
        "summary_month": "През месеца има {count} записа.",
        "summary_emotions": "Най-често се появяват {emotions}.",
        "summary_triggers": "Най-често са свързани с {triggers}.",
        "summary_best_day": "Най-добре изглежда {day}.",
        "summary_worst_day": "Най-трудно изглежда {day}.",
        "patterns_none": "Все още няма достатъчно записи, за да се видят повтарящи се неща.",
        "compare_better": "В сравнение с предишните записи настроението ти изглежда по-добро, което може да подсказва, че нещата се подобряват.",
        "compare_worse": "В сравнение с предишните записи настроението ти изглежда по-ниско. Това може да подсказва, че последните дни са били по-натоварени.",
        "compare_same": "Настроението ти изглежда близко до това в предишните записи.",
        "compare_stress_up": "Напрежението изглежда по-силно от обикновено.",
        "compare_stress_down": "Напрежението изглежда по-слабо от обикновено.",
        "compare_new_topics": "Нови теми този път: {topics}.",
        "compare_repeated": "Отново се появява темата за {triggers}.",
        "and": "и",
    },
    "en": {
        "disclaimer": "This is a possible interpretation, not a diagnosis. Elix does not replace a psychologist.",
        "crisis_reflection": (
            "What you shared sounds really heavy, and it matters that you put it into words. "
            "You do not have to carry this alone."
        ),
        "crisis_support": (
            "What you shared sounds really heavy, and I am glad you wrote it down. "
            "You are not alone and you do not have to handle this by yourself. "
            "Please talk to an adult you trust today – a parent, a teacher or the school counsellor. "
            "In Bulgaria you can also call the child helpline 116 111 – it is free and open 24/7. "
            "If you are in immediate danger, call 112."
        ),
        "crisis_step_talk": "Talk to an adult you trust today.",
        "crisis_step_call": "Call 116 111 – it is free and open at any time.",
        "chat_unavailable": (
            "I can't answer right now. Please try again in a moment – until then you could write "
            "your thoughts in the journal."
        ),
        "model_busy": "Lots of people are using this right now. Please try again in a minute.",
        "about_assistant": (
            "I'm the assistant inside Elix – a computer program, not a person and not a psychologist. "
            "I run only on this computer and I don't share technical details about myself. "
            "I'm here to help you understand your feelings – how was your day?"
        ),
        "no_system_info": (
            "I can't help with that – I don't share technical details about the site or the computer. "
            "If you like, tell me how you're doing today."
        ),
        "chat_rephrase": "Tell me a bit more – what's on your mind right now?",
        "no_diagnosis": (
            "I'm a mood-tracking tool, so I can't tell whether you have a condition – only a specialist, "
            "like the school counsellor or a doctor, can do that. What I can do is show you what your diary has logged."
        ),
        "no_entries_week": "There are no entries this week yet. Write a few lines to see a summary.",
        "no_entries_month": "There are no entries this month yet. Write a few lines to see a summary.",
        "no_previous": "This is your first entry, so there is nothing to compare it with yet.",
        "summary_week": "There are {count} entries this week.",
        "summary_month": "There are {count} entries this month.",
        "summary_emotions": "The feelings that come up most are {emotions}.",
        "summary_triggers": "They are mostly linked to {triggers}.",
        "summary_best_day": "{day} looks like the best day.",
        "summary_worst_day": "{day} looks like the hardest day.",
        "patterns_none": "There are not enough entries yet to see anything repeating.",
        "compare_better": "Compared with your earlier entries your mood looks better, which may suggest things are improving.",
        "compare_worse": "Compared with your earlier entries your mood looks lower. This may suggest the last few days were heavier.",
        "compare_same": "Your mood looks close to your earlier entries.",
        "compare_stress_up": "Tension seems stronger than usual.",
        "compare_stress_down": "Tension seems lighter than usual.",
        "compare_new_topics": "New topics this time: {topics}.",
        "compare_repeated": "The topic of {triggers} comes up again.",
        "and": "and",
    },
}

# used when the model is down: one safe, general tip per type
FALLBACK_RECOMMENDATIONS = {
    "bg": {
        "breathing": "Вдишай за 4 секунди, задръж за 4 и издишай за 6. Повтори пет пъти.",
        "mindfulness": "Назови наум пет неща, които виждаш около себе си в момента.",
        "relaxation": "Пусни си любима песен и я изслушай докрай, без да правиш нищо друго.",
        "journaling_prompt": "Напиши три изречения за това кое беше най-хубавото днес.",
        "habit": "Остави телефона настрана половин час преди сън тази вечер.",
        "time_management": "Избери най-важната задача за утре и я раздели на три малки стъпки.",
        "study_break": "След 25 минути учене стани и се раздвижи за 5 минути.",
        "goal": "Днес направи едно малко нещо само за себе си.",
    },
    "en": {
        "breathing": "Breathe in for 4 seconds, hold for 4 and breathe out for 6. Repeat five times.",
        "mindfulness": "Silently name five things you can see around you right now.",
        "relaxation": "Play a favourite song and listen to the end without doing anything else.",
        "journaling_prompt": "Write three sentences about the best part of today.",
        "habit": "Put your phone away half an hour before sleep tonight.",
        "time_management": "Pick tomorrow's most important task and split it into three small steps.",
        "study_break": "After 25 minutes of studying, stand up and move for 5 minutes.",
        "goal": "Do one small thing just for yourself today.",
    },
}


def text(locale: str | None, key: str, **values: object) -> str:
    template = _TEXT[normalize_locale(locale)][key]
    return template.format(**values) if values else template


def emotion_name(locale: str | None, key: str) -> str:
    return EMOTION_NAMES[normalize_locale(locale)].get(key, key)


def trigger_name(locale: str | None, key: str) -> str:
    return TRIGGER_NAMES[normalize_locale(locale)].get(key, key)


def weekday_name(locale: str | None, weekday: int) -> str:
    return WEEKDAY_NAMES[normalize_locale(locale)][weekday % 7]


def join_words(locale: str | None, words: list[str]) -> str:
    """"a", "a and b", "a, b and c" in the given language."""
    words = [w for w in words if w]
    if len(words) <= 1:
        return "".join(words)
    return f"{', '.join(words[:-1])} {text(locale, 'and')} {words[-1]}"
