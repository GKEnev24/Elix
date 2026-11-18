from __future__ import annotations

import uuid
from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from .base import IdMixin, Model, TimestampMixin, in_list, user_fk
from .catalog import GOAL_STATUSES, SUGGESTION_TYPES


class Goal(IdMixin, TimestampMixin, Model):
    __tablename__ = "goals"
    __table_args__ = (
        sa.CheckConstraint(in_list("status", GOAL_STATUSES), name="ck_goals_status"),
        sa.CheckConstraint(in_list("type", SUGGESTION_TYPES), name="ck_goals_type"),
        sa.Index("ix_goals_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    text: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    type: Mapped[str] = mapped_column(
        sa.String(20), nullable=False, default="goal", server_default="goal"
    )
    due_date: Mapped[date | None] = mapped_column(sa.Date)
    status: Mapped[str] = mapped_column(
        sa.String(10), nullable=False, default="active", server_default="active"
    )
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))


class Recommendation(IdMixin, Model):
    __tablename__ = "recommendations"
    __table_args__ = (
        sa.CheckConstraint(in_list("type", SUGGESTION_TYPES), name="ck_recommendations_type"),
        sa.Index("ix_recommendations_user_generated", "user_id", sa.text("generated_at DESC")),
    )

    user_id: Mapped[uuid.UUID] = user_fk()
    type: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )
    dismissed: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )
