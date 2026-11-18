"""Texts of the API error messages, in Bulgarian and English.

The UI shows `message` as it is, so it is written for the user. The `error`
code next to it stays in English and is what scripts should check.
"""

from __future__ import annotations

MESSAGES: dict[str, dict[str, str]] = {
    "invalid_input": {
        "bg": "Някои полета не са попълнени правилно.",
        "en": "Some fields are not filled in correctly.",
    },
    "invalid_json": {
        "bg": "Заявката не е във формат JSON.",
        "en": "The request body is not valid JSON.",
    },
    "login_required": {
        "bg": "Първо влез в профила си.",
        "en": "Please sign in first.",
    },
    "invalid_credentials": {
        "bg": "Имейлът или паролата не са верни.",
        "en": "The email or password is not correct.",
    },
    "email_taken": {
        "bg": "Вече има профил с този имейл. Опитай да влезеш.",
        "en": "There is already an account with this email. Try signing in.",
    },
    "wrong_password": {
        "bg": "Паролата не е вярна.",
        "en": "The password is not correct.",
    },
    "wrong_pin": {
        "bg": "Грешен ПИН.",
        "en": "Wrong PIN.",
    },
    "invalid_token": {
        "bg": "Връзката за нова парола е невалидна или е изтекла. Поискай нова.",
        "en": "This password reset link is not valid or has expired. Ask for a new one.",
    },
    "invalid_timezone": {
        "bg": "Непозната часова зона.",
        "en": "Unknown time zone.",
    },
    "not_found": {
        "bg": "Не е намерено.",
        "en": "Not found.",
    },
    "unknown_emotion": {
        "bg": "Непозната емоция.",
        "en": "Unknown emotion.",
    },
    "ai_consent_required": {
        "bg": "За да използваш AI анализа, първо разреши го в настройките за поверителност.",
        "en": "To use the AI analysis, first allow it in your privacy settings.",
    },
    "ai_unavailable": {
        "bg": "AI анализът не е достъпен в момента. Опитай отново след малко.",
        "en": "The AI analysis is not available right now. Try again in a moment.",
    },
    "ai_busy": {
        "bg": "AI анализът е зает в момента. Опитай отново след минута.",
        "en": "The AI is busy right now. Try again in a minute.",
    },
    "account_locked": {
        "bg": "Твърде много грешни опити за вход. Изчакай малко и опитай отново.",
        "en": "Too many wrong sign-in attempts. Wait a little and try again.",
    },
    "rate_limited": {
        "bg": "Твърде много опити. Изчакай малко и опитай отново.",
        "en": "Too many attempts. Wait a little and try again.",
    },
    "server_error": {
        "bg": "Нещо се обърка. Опитай отново.",
        "en": "Something went wrong. Please try again.",
    },
}


def message(code: str, locale: str | None = None) -> str:
    if locale is None:
        try:
            from app.i18n import get_locale

            locale = get_locale()
        except ImportError:
            locale = "bg"
    texts = MESSAGES.get(code)
    if texts is None:
        return code
    return texts.get(locale) or texts["en"]
