"""/api/auth, /api/account and /api/privacy."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

import re

from pydantic import AfterValidator, BeforeValidator, Field

from .common import Locale, Schema, UtcDateTime

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _email(value: str) -> str:
    # a format check only: local addresses such as demo@elix.local must work too
    value = value.strip().lower()
    if not _EMAIL.match(value):
        raise ValueError("not a valid email address")
    return value


EmailStr = Annotated[str, Field(max_length=254), AfterValidator(_email)]

Password = Annotated[str, Field(min_length=8, max_length=200)]
DisplayName = Annotated[str, Field(min_length=1, max_length=80)]
def _blank_to_none(value):
    return None if isinstance(value, str) and not value.strip() else value


# a short label such as "13-14" or "15-18"; the settings page offers the choices.
# An empty choice ("") means "not set".
AgeGroup = Annotated[str, Field(min_length=1, max_length=20, pattern=r"^[0-9a-z_+\-]+$")]
AgeGroupIn = Annotated[AgeGroup | None, BeforeValidator(_blank_to_none)]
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
    age_group: AgeGroupIn = None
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


# ---------- privacy page ----------

Pin = Annotated[str, Field(pattern=r"^[0-9]{4,8}$")]


class AiModeOut(Schema):
    local: bool = True  # the model runs on this computer; nothing is sent outside
    model: str
    consent: bool
    # using the AI features means following the model's terms and prohibited-use policy
    terms_url: str = "https://gemma.ai/resources/terms"
    prohibited_use_url: str = "https://gemma.ai/resources/prohibited-use"


class AppLockOut(Schema):
    enabled: bool
    relock_minutes: int  # the page locks again after this many minutes in the background


class PrivacySummaryOut(Schema):
    """GET /api/privacy/summary: what is stored, where the AI runs, and the choices."""

    counts: dict[str, int]
    ai: AiModeOut
    app_lock: AppLockOut
    export_url: str = "/api/privacy/export"
    delete_data_url: str = "/api/privacy/data"
    delete_account_url: str = "/api/account"


class PinSetIn(Schema):
    pin: Pin
    password: str  # the account password, so nobody at an unlocked screen can set it


class PinClearIn(Schema):
    password: str


class PinCheckIn(Schema):
    pin: Annotated[str, Field(min_length=1, max_length=8)]
