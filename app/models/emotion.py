from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from .base import CreatedMixin, IdMixin, Model
from .catalog import (
    DEFAULT_CUSTOM_COLOR,
    VALENCE_MAX,
    VALENCE_MIN,
    custom_emotion_key,
)


class Emotion(IdMixin, CreatedMixin, Model):
    """Built-in emotions (owner is null) and the ones users add themselves."""

    __tablename__ = "emotions"
    __table_args__ = (
        sa.CheckConstraint(
            f"valence BETWEEN {VALENCE_MIN} AND {VALENCE_MAX}", name="ck_emotions_valence"
        ),
        # a built-in has no owner, a custom one always has
        sa.CheckConstraint(
            "is_builtin = (owner_user_id IS NULL)", name="ck_emotions_builtin_owner"
        ),
        sa.UniqueConstraint("owner_user_id", "label", name="uq_emotions_owner_label"),
    )

    # "joy" for built-ins, "custom:<id>" for a user's own
    key: Mapped[str] = mapped_column(sa.String(60), nullable=False, unique=True)
    # the name the user typed, null for built-ins (the UI translates their key)
    label: Mapped[str | None] = mapped_column(sa.String(40))
    valence: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    is_builtin: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    color: Mapped[str] = mapped_column(sa.String(9), nullable=False)

    @classmethod
    def custom(
        cls, user_id: uuid.UUID, label: str, valence: int, color: str | None = None
    ) -> Emotion:
        emotion_id = uuid.uuid4()
        return cls(
            id=emotion_id,
            key=custom_emotion_key(emotion_id),
            label=label,
            valence=valence,
            is_builtin=False,
            owner_user_id=user_id,
            color=color or DEFAULT_CUSTOM_COLOR,
        )

    def __repr__(self) -> str:
        return f"<Emotion {self.key}>"
