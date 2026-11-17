"""/api/auth, /api/account and /api/privacy."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import EmailStr, Field

from .common import Locale, Schema, UtcDateTime

Password = Annotated[str, Field(min_length=8, max_length=200)]
DisplayName = Annotated[str, Field(min_length=1, max_length=80)]
AgeGroup = Literal["under_13", "13_15", "16_18", "19_plus"]
AvatarColor = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
ProfileVisibility = Literal["private", "public"]


# ---------- auth ----------


class RegisterIn(Schema):
    email: EmailStr
    display_name: DisplayName
    password: Password
    language: Locale | None = None  # defaults to the language of the page


class LoginIn(Schema):
    email: EmailStr
    password: Annotated[str, Field(min_length=1, max_length=200)]
    remember: bool = False


class ForgotPasswordIn(Schema):
    email: EmailStr


class ResetPasswordIn(Schema):
    token: Annotated[str, Field(min_length=10, max_length=200)]
    password: Password


class UserOut(Schema):
    id: UUID
    email: EmailStr
    display_name: str
    language: Locale
    timezone: str
    age_group: AgeGroup | None = None
    avatar_color: str | None = None
    ai_consent: bool
    created_at: UtcDateTime


class MeOut(Schema):
    """GET /api/auth/me. `user` is null for a visitor."""

    user: UserOut | None


# ---------- account ----------


class ProfileUpdateIn(Schema):
    """PATCH /api/account/profile, send only what changes."""

    display_name: DisplayName | None = None
    language: Locale | None = None
    timezone: Annotated[str, Field(max_length=64)] | None = None
    age_group: AgeGroup | None = None
    avatar_color: AvatarColor | None = None


class ChangePasswordIn(Schema):
    current_password: str
    new_password: Password


class DeleteAccountIn(Schema):
    password: str


# ---------- privacy ----------


class PrivacyOut(Schema):
    ai_consent: bool
    consent_at: UtcDateTime | None = None
    profile_visibility: ProfileVisibility
    analytics_opt_in: bool


class PrivacyUpdateIn(Schema):
    ai_consent: bool | None = None
    profile_visibility: ProfileVisibility | None = None
    analytics_opt_in: bool | None = None


class DeleteDataIn(Schema):
    """DELETE /api/privacy/data wipes the entries and keeps the account."""

    password: str
