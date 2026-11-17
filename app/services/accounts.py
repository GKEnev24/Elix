"""Accounts: sign-up, sign-in, password reset and the profile."""

from __future__ import annotations

import hashlib
import secrets
import smtplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import sqlalchemy as sa
from flask import current_app, request
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import PasswordResetToken, User
from app.repositories import notifications as settings_repo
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
    return db.session.scalar(sa.select(User).where(User.email == normalize_email(email)))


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
    db.session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_token_hash(token),
            expires_at=datetime.now(UTC) + RESET_TOKEN_TTL,
        )
    )
    db.session.flush()
    return token


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def use_reset_token(token: str, new_password: str) -> bool:
    row = db.session.scalar(
        sa.select(PasswordResetToken).where(PasswordResetToken.token_hash == _token_hash(token))
    )
    now = datetime.now(UTC)
    if row is None or row.used_at is not None or _aware(row.expires_at) < now:
        return False
    user = db.session.get(User, row.user_id)
    if user is None or not user.is_active:
        return False

    user.password_hash = hash_password(new_password)
    # this link and every other open link of the user stop working
    db.session.execute(
        sa.update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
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
    link = f"{request.host_url.rstrip('/')}/reset-password/{token}"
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
