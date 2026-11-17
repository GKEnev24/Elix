"""Personal goals and saved recommendations."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import Goal, Recommendation

from ._common import NotFound, as_uuid


def create_goal(
    session: Session, user_id, *, text: str, type: str = "goal", due_date: date | None = None
) -> Goal:
    goal = Goal(user_id=as_uuid(user_id), text=text, type=type, due_date=due_date)
    session.add(goal)
    session.flush()
    return goal


def get_goal(session: Session, user_id, goal_id) -> Goal:
    goal = session.scalar(
        sa.select(Goal).where(Goal.id == as_uuid(goal_id), Goal.user_id == as_uuid(user_id))
    )
    if goal is None:
        raise NotFound("goal")
    return goal


def list_goals(session: Session, user_id, *, status: str | None = None) -> list[Goal]:
    query = sa.select(Goal).where(Goal.user_id == as_uuid(user_id))
    if status:
        query = query.where(Goal.status == status)
    return list(session.scalars(query.order_by(Goal.created_at.desc())))


def update_goal(
    session: Session,
    user_id,
    goal_id,
    *,
    text: str | None = None,
    status: str | None = None,
    due_date: date | None = None,
    clear_due_date: bool = False,
) -> Goal:
    goal = get_goal(session, user_id, goal_id)
    if text is not None:
        goal.text = text
    if due_date is not None or clear_due_date:
        goal.due_date = None if clear_due_date else due_date
    if status is not None and status != goal.status:
        goal.status = status
        goal.completed_at = datetime.now(UTC) if status == "done" else None
    session.flush()
    return goal


def delete_goal(session: Session, user_id, goal_id) -> None:
    session.delete(get_goal(session, user_id, goal_id))
    session.flush()


def goals_due(session: Session, user_id, day: date) -> list[Goal]:
    """Active goals due on or before the day, for reminders."""
    return list(
        session.scalars(
            sa.select(Goal)
            .where(
                Goal.user_id == as_uuid(user_id),
                Goal.status == "active",
                Goal.due_date.is_not(None),
                Goal.due_date <= day,
            )
            .order_by(Goal.due_date)
        )
    )


# ------------------------------------------------------------ recommendations


def add_recommendations(
    session: Session, user_id, items: Iterable[tuple[str, str]]
) -> list[Recommendation]:
    """items: (type, text) pairs."""
    rows = [Recommendation(user_id=as_uuid(user_id), type=t, text=text) for t, text in items]
    session.add_all(rows)
    session.flush()
    return rows


def list_recommendations(
    session: Session, user_id, *, include_dismissed: bool = False, limit: int = 20
) -> list[Recommendation]:
    query = sa.select(Recommendation).where(Recommendation.user_id == as_uuid(user_id))
    if not include_dismissed:
        query = query.where(Recommendation.dismissed.is_(False))
    return list(session.scalars(query.order_by(Recommendation.generated_at.desc()).limit(limit)))


def dismiss_recommendation(session: Session, user_id, recommendation_id) -> None:
    row = session.scalar(
        sa.select(Recommendation).where(
            Recommendation.id == as_uuid(recommendation_id),
            Recommendation.user_id == as_uuid(user_id),
        )
    )
    if row is None:
        raise NotFound("recommendation")
    row.dismissed = True
    session.flush()
