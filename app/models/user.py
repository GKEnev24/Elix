from __future__ import annotations

import uuid
from datetime import datetime, time

import sqlalchemy as sa
from flask_login import UserMixin
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import CreatedMixin, IdMixin, Model, TimestampMixin, in_list, user_fk
from .catalog import DEFAULT_LOCALE, LOCALES, PROFILE_VISIBILITIES


class User(UserMixin, IdMixin, TimestampMixin, Model):
    __tablename__ = "users"
    __table_args__ = (
        sa.CheckConstraint("email = lower(email)", name="ck_users_email_lower"),
        sa.CheckConstraint(in_list("language", LOCALES), name="ck_users_language"),
    )

    email: Mapped[str] = mapped_column(sa.String(254), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    language: Mapped[str] = mapped_column(
        sa.String(5), nullable=False, default=DEFAULT_LOCALE, server_default=DEFAULT_LOCALE
    )
    timezone: Mapped[str] = mapped_column(
        sa.String(64), nullable=False, default="Europe/Sofia", server_default="Europe/Sofia"
    )
    age_group: Mapped[str | None] = mapped_column(sa.String(20))
    avatar_color: Mapped[str | None] = mapped_column(sa.String(9))
    # optional app-lock PIN, only its hash
    pin_hash: Mapped[str | None] = mapped_column(sa.String(255))
    is_active: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )

    privacy: Mapped[PrivacySettings | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan", passive_deletes=True
    )
    notification_settings: Mapped[NotificationSettings | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<User {self.id}>"


class PasswordResetToken(IdMixin, CreatedMixin, Model):
    __tablename__ = "password_reset_tokens"

    user_id: Mapped[uuid.UUID] = user_fk(index=True)
    # only the hash of the token is stored
    token_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))


class PrivacySettings(TimestampMixin, Model):
    __tablename__ = "privacy_settings"
    __table_args__ = (
        sa.CheckConstraint(
            in_list("profile_visibility", PROFILE_VISIBILITIES),
            name="ck_privacy_profile_visibility",
        ),
    )

    user_id: Mapped[uuid.UUID] = user_fk(primary_key=True)
    # entries go to the model only after the user agrees
    ai_consent: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )
    consent_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    profile_visibility: Mapped[str] = mapped_column(
        sa.String(10), nullable=False, default="private", server_default="private"
    )
    analytics_opt_in: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )

    user: Mapped[User] = relationship(back_populates="privacy")


class NotificationSettings(TimestampMixin, Model):
    __tablename__ = "notification_settings"

    user_id: Mapped[uuid.UUID] = user_fk(primary_key=True)
    # master switch, off silences everything below
    enabled: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    checkin_enabled: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    checkin_time: Mapped[time] = mapped_column(
        sa.Time, nullable=False, default=time(19, 0), server_default="19:00"
    )
    journal_enabled: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )
    journal_time: Mapped[time] = mapped_column(
        sa.Time, nullable=False, default=time(21, 0), server_default="21:00"
    )
    weekly_summary_enabled: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    goal_reminders_enabled: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )

    user: Mapped[User] = relationship(back_populates="notification_settings")
