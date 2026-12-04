"""The user's personal safety plan: one row per user."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import SafetyPlan

from ._common import as_uuid

PARTS = ("warning_signs", "coping", "distractions", "contacts", "reasons", "safe_words", "warning_words")


def get_plan(session: Session, user_id) -> SafetyPlan | None:
    return session.get(SafetyPlan, as_uuid(user_id))


def save_plan(session: Session, user_id, parts: dict) -> SafetyPlan:
    """Create or replace the plan; parts not given keep their value."""
    plan = get_plan(session, user_id)
    if plan is None:
        plan = SafetyPlan(user_id=as_uuid(user_id), **{p: [] for p in PARTS})
        session.add(plan)
    for part in PARTS:
        if part in parts:
            setattr(plan, part, list(parts[part]))
    session.flush()
    return plan


def plan_dict(plan: SafetyPlan | None) -> dict:
    """The plan as plain data; an empty plan when there is none yet."""
    if plan is None:
        return {p: [] for p in PARTS} | {"updated_at": None}
    return {p: list(getattr(plan, p) or []) for p in PARTS} | {
        "updated_at": plan.updated_at.isoformat() if plan.updated_at else None}
