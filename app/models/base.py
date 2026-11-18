"""Shared column helpers for all models."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db

Model = db.Model

# JSONB on Postgres, plain JSON elsewhere (the sqlite test database)
JSONType = sa.JSON().with_variant(JSONB(), "postgresql")


def json_list(**kwargs):
    """A JSON array column that is never null."""
    return mapped_column(
        JSONType, nullable=False, default=list, server_default=sa.text("'[]'"), **kwargs
    )


def utcnow() -> datetime:
    """Set in Python so the value compares the same way on every database."""
    return datetime.now(UTC)


def in_list(column: str, values: tuple[str, ...]) -> str:
    """SQL for a check constraint: column IN ('a', 'b', ...)."""
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"


def user_fk(**kwargs) -> Mapped[uuid.UUID]:
    """Owner column. Deleting the user deletes the row."""
    return mapped_column(
        sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, **kwargs
    )


class IdMixin:
    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)


class CreatedMixin:
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )


class TimestampMixin(CreatedMixin):
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
    )
