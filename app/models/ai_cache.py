from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from .base import IdMixin, JSONType, Model, TimestampMixin, in_list, user_fk
from .catalog import AI_CACHE_KINDS, AI_CACHE_SOURCES, LOCALES


class AiCache(IdMixin, TimestampMixin, Model):
    """The last AI result of each kind per user and language, so pages never wait for the model.

    The result is valid while input_hash equals the hash of the current input
    and expires_at (set only for fallback results) has not passed. No entry
    text is stored here, only what the model produced.
    """

    __tablename__ = "ai_cache"
    __table_args__ = (
        sa.UniqueConstraint("user_id", "kind", "locale", name="uq_ai_cache_user_kind_locale"),
        sa.CheckConstraint(in_list("kind", AI_CACHE_KINDS), name="ck_ai_cache_kind"),
        sa.CheckConstraint(in_list("locale", LOCALES), name="ck_ai_cache_locale"),
        sa.CheckConstraint(in_list("source", AI_CACHE_SOURCES), name="ck_ai_cache_source"),
        sa.CheckConstraint("length(input_hash) = 64", name="ck_ai_cache_input_hash"),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    kind: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    locale: Mapped[str] = mapped_column(sa.String(5), nullable=False)
    # SHA-256 hex of everything the result was made from
    input_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    result: Mapped[dict] = mapped_column(JSONType, nullable=False)
    source: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
