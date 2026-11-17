"""Accounts: sign-up, sign-in, password reset and the profile."""

from __future__ import annotations

import hashlib
import secrets
import smtplib
import threading
import time
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app, request
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import User
from app.repositories import notifications as settings_repo
from app.repositories import users as users_repo
from app.schemas.auth import UserOut

RESET_TOKEN_TTL = timedelta(hours=1)

# compared against when the email is unknown, so a wrong email takes as long as a wrong password
_DUMMY_HASH = generate_password_hash("not-a-real-password")


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def password_matches(user: User, password: str) -> bool:
    return check_password_hash(user.password_hash, password)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def find_by_email(email: str) -> User | None:
    return users_repo.get_by_email(db.session, email)


def is_timezone(name: str) -> bool:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def create_user(*, email: str, password: str, display_name: str, language: str) -> User:
    """Flushes, does not commit. The caller checks first that the email is free."""
    user = User(
        email=normalize_email(email),
        password_hash=hash_password(password),
        display_name=display_name,
        language=language,
    )
    db.session.add(user)
    db.session.flush()
    # both settings rows with their defaults: no AI consent, reminders on
    settings_repo.get_privacy(db.session, user.id)
    settings_repo.get_notification_settings(db.session, user.id)
    return user


def authenticate(email: str, password: str) -> User | None:
    user = find_by_email(email)
    if user is None:
        check_password_hash(_DUMMY_HASH, password)
        return None
    if not password_matches(user, password) or not user.is_active:
        return None
    return user


def demo_allowed(user: User) -> bool:
    """The seeded demo account cannot sign in on a production server unless ELIX_ENABLE_DEMO=1."""
    from app.seed import DEMO_EMAIL

    if user.email != DEMO_EMAIL:
        return True
    return not current_app.config.get("PRODUCTION") or bool(current_app.config.get("ENABLE_DEMO"))


# ------------------------------------------------------------ login lockout
# Failed sign-ins per email, kept in memory (one server process). After
# LOGIN_MAX_FAILURES failures the email is locked for LOGIN_LOCK_MINUTES,
# whether the account exists or not, so the lock reveals nothing.

_failures: dict[str, list[float]] = {}
_failures_lock = threading.Lock()


def _window() -> float:
    return current_app.config.get("LOGIN_LOCK_MINUTES", 15) * 60


def _recent(email: str, now: float) -> list[float]:
    times = [t for t in _failures.get(email, []) if now - t < _window()]
    if times:
        _failures[email] = times
    else:
        _failures.pop(email, None)
    return times


def is_locked(email: str) -> bool:
    return lock_seconds(email) > 0


def lock_seconds(email: str) -> int:
    """Seconds until this email may try again; 0 when it is not locked."""
    key, now = normalize_email(email), time.monotonic()
    limit = current_app.config.get("LOGIN_MAX_FAILURES", 5)
    with _failures_lock:
        times = _recent(key, now)
        if len(times) < limit:
            return 0
        # unlocked once the oldest failure that still counts leaves the window
        return max(1, int(times[-limit] + _window() - now) + 1)


def record_failure(email: str) -> None:
    key, now = normalize_email(email), time.monotonic()
    with _failures_lock:
        _failures[key] = [*_recent(key, now), now]
        # keep the table small even under a flood of made-up emails
        if len(_failures) > 10_000:
            oldest = sorted(_failures, key=lambda k: _failures[k][-1])[:5_000]
            for k in oldest:
                _failures.pop(k, None)


def clear_failures(email: str) -> None:
    with _failures_lock:
        _failures.pop(normalize_email(email), None)


def user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        language=user.language,
        timezone=user.timezone,
        age_group=user.age_group,
        avatar_color=user.avatar_color,
        ai_consent=settings_repo.has_ai_consent(db.session, user.id),
        created_at=user.created_at or datetime.now(UTC),
    )


# ------------------------------------------------------------ password reset


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_reset_token(user: User) -> str:
    """A new single-use token; only its hash is stored."""
    token = secrets.token_urlsafe(32)
    users_repo.add_reset_token(
        db.session, user.id, _token_hash(token), datetime.now(UTC) + RESET_TOKEN_TTL
    )
    return token


def use_reset_token(token: str, new_password: str) -> bool:
    # None when unknown, already used or expired
    row = users_repo.find_reset_token(db.session, _token_hash(token))
    if row is None:
        return False
    user = db.session.get(User, row.user_id)
    if user is None or not user.is_active:
        return False

    user.password_hash = hash_password(new_password)
    # this link and every other open link of the user stop working
    users_repo.use_reset_tokens(db.session, user.id)
    return True


_RESET_MAIL = {
    "bg": (
        "Нова парола за Elix",
        "Здравей, {name}!\n\nПолучихме молба за нова парола за профила ти в Elix.\n"
        "Отвори тази връзка до един час, за да избереш нова парола:\n\n{link}\n\n"
        "Ако не си поискал(а) това, просто игнорирай писмото. Паролата ти остава същата.\n",
    ),
    "en": (
        "Reset your Elix password",
        "Hi {name},\n\nWe got a request to reset the password of your Elix account.\n"
        "Open this link within one hour to choose a new password:\n\n{link}\n\n"
        "If you did not ask for this, ignore this email. Your password stays the same.\n",
    ),
}


def send_reset_link(user: User, token: str) -> None:
    from app.security import public_url

    link = f"{public_url()}/reset-password/{token}"
    subject, text = _RESET_MAIL.get(user.language, _RESET_MAIL["en"])
    text = text.format(name=user.display_name, link=link)
    config = current_app.config

    if not config.get("MAIL_SERVER"):
        # development without SMTP: the link goes to the server console only
        current_app.logger.warning("Password reset link (no MAIL_SERVER set): %s", link)
        return

    mail = EmailMessage()
    mail["Subject"] = subject
    mail["From"] = config["MAIL_FROM"]
    mail["To"] = user.email
    mail.set_content(text)
    try:
        with smtplib.SMTP(config["MAIL_SERVER"], config["MAIL_PORT"], timeout=15) as smtp:
            if config.get("MAIL_USE_TLS"):
                smtp.starttls()
            if config.get("MAIL_USERNAME"):
                smtp.login(config["MAIL_USERNAME"], config.get("MAIL_PASSWORD") or "")
            smtp.send_message(mail)
    except (OSError, smtplib.SMTPException):
        # the answer to the visitor is the same either way, so only log it
        current_app.logger.exception("could not send the password reset email")
