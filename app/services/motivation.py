"""The message of the day on the dashboard. The same message all day, a new one tomorrow."""

from __future__ import annotations

from datetime import date

MESSAGES: dict[str, list[str]] = {
    "bg": [
        "Малките стъпки също са стъпки напред.",
        "Не е нужно да имаш всички отговори днес.",
        "Да забележиш как се чувстваш вече е грижа за себе си.",
        "Почивката не е загубено време.",
        "Един лош ден не означава лош живот.",
        "Можеш да започнеш отначало във всеки момент от деня.",
        "Бъди към себе си толкова мил, колкото към приятел.",
        "Не всичко трябва да е перфектно, за да е достатъчно добро.",
        "Помоли за помощ, когато ти трябва. Това е смелост.",
        "Днес е добър ден за едно малко добро нещо.",
        "Чувствата идват и си отиват. Ти оставаш.",
        "Направи една задача наведнъж.",
        "Сравнявай се само с вчерашния си аз.",
        "Едно дълбоко вдишване може да промени следващата минута.",
    ],
    "en": [
        "Small steps are still steps forward.",
        "You don't need to have every answer today.",
        "Noticing how you feel is already a way of looking after yourself.",
        "Rest is not wasted time.",
        "One bad day is not a bad life.",
        "You can start again at any moment of the day.",
        "Be as kind to yourself as you would be to a friend.",
        "It doesn't have to be perfect to be good enough.",
        "Asking for help when you need it takes courage.",
        "Today is a good day for one small good thing.",
        "Feelings come and go. You stay.",
        "Do one task at a time.",
        "Compare yourself only with who you were yesterday.",
        "One deep breath can change the next minute.",
    ],
}


def message_for(day: date, locale: str) -> str:
    texts = MESSAGES.get(locale) or MESSAGES["en"]
    return texts[day.toordinal() % len(texts)]
