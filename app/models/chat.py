from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import CreatedMixin, IdMixin, JSONType, Model, TimestampMixin, in_list, user_fk
from .catalog import CHAT_ROLES


class Conversation(IdMixin, TimestampMixin, Model):
    __tablename__ = "conversations"
    __table_args__ = (
        sa.Index("ix_conversations_user_updated", "user_id", sa.text("updated_at DESC")),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    title: Mapped[str | None] = mapped_column(sa.String(120))

    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ChatMessage.created_at",
    )


class ChatMessage(IdMixin, CreatedMixin, Model):
    __tablename__ = "chat_messages"
    __table_args__ = (
        sa.CheckConstraint(in_list("role", CHAT_ROLES), name="ck_chat_messages_role"),
        sa.Index("ix_chat_messages_conversation_created", "conversation_id", "created_at"),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(sa.String(10), nullable=False)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    crisis: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )
    # what the assistant noted in this reply, only on assistant messages:
    # {"event", "people", "emotions": [{"key", "intensity"}], "triggers", "energy"}
    log: Mapped[dict | None] = mapped_column(JSONType)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class Notification(IdMixin, CreatedMixin, Model):
    __tablename__ = "notifications"
    __table_args__ = (
        sa.Index("ix_notifications_user_created", "user_id", sa.text("created_at DESC")),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    # checkin, journal, weekly_summary, goal
    type: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    text: Mapped[str] = mapped_column(sa.String(500), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
