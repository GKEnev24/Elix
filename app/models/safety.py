from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from .base import Model, TimestampMixin, user_fk


class SafetyPlan(TimestampMixin, Model):
    """A personal safety plan (after Stanley & Brown), one per user, filled in on a calm day.

    Each part is a short list the user picks or writes. Contacts are [{"name", "phone"}].
    """

    __tablename__ = "safety_plans"

    user_id: Mapped[uuid.UUID] = user_fk(primary_key=True)
    warning_signs: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    coping: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    distractions: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    contacts: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    reasons: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
