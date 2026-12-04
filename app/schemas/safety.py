from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import Field, StringConstraints

from .common import Schema

Item = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Items = Annotated[list[Item], Field(max_length=10)]
# a phrase for the crisis check: at least 3 characters, so one letter cannot match everything
Phrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)]
Phrases = Annotated[list[Phrase], Field(max_length=10)]


class Contact(Schema):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30, pattern=r"^[0-9+()\- ]*$")] = ""


class SafetyPlanIn(Schema):
    """PUT /api/safety-plan: send the parts that change."""

    warning_signs: Items | None = None
    coping: Items | None = None
    distractions: Items | None = None
    contacts: Annotated[list[Contact], Field(max_length=8)] | None = None
    reasons: Items | None = None
    safe_words: Phrases | None = None
    warning_words: Phrases | None = None


class SafetyPlanOut(Schema):
    warning_signs: list[str]
    coping: list[str]
    distractions: list[str]
    contacts: list[Contact]
    reasons: list[str]
    safe_words: list[str] = []
    warning_words: list[str] = []
    updated_at: datetime | None = None
