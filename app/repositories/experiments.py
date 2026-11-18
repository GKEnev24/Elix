"""Personal experiments: "do X on some days" and compare those days with the others.

The comparison is an association between days, never a cause: the result
says how the days differed, not why.
"""

from __future__ import annotations

from datetime import date, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session, selectinload

from app.models import FACTOR_COLUMNS, Experiment, ExperimentDay
from app.models.catalog import EXPERIMENT_STATUSES, MIN_SAMPLE_DAYS

from ._common import NotFound, as_uuid, range_bounds, today
from .factors import factors_range

_EDITABLE = {"title", "action_text", "hypothesis", "target", "planned_days_per_week",
             "start_date", "end_date", "status", "from_suggestion"}


def create_experiment(
    session: Session,
    user_id,
    *,
    title: str,
    action_text: str,
    start_date: date,
    end_date: date,
    target: str = "mood_score",
    planned_days_per_week: int = 7,
    hypothesis: str | None = None,
    status: str = "active",
    from_suggestion: bool = False,
) -> Experiment:
    experiment = Experiment(
        user_id=as_uuid(user_id), title=title, action_text=action_text,
        start_date=start_date, end_date=end_date, target=target,
        planned_days_per_week=planned_days_per_week, hypothesis=hypothesis,
        status=status, from_suggestion=from_suggestion,
    )
    session.add(experiment)
    session.flush()
    return experiment


def get_experiment(session: Session, user_id, experiment_id) -> Experiment:
    """With its days, oldest first."""
    experiment = session.scalar(
        sa.select(Experiment)
        .options(selectinload(Experiment.days))
        .where(Experiment.id == as_uuid(experiment_id), Experiment.user_id == as_uuid(user_id))
    )
    if experiment is None:
        raise NotFound("experiment")
    return experiment


def list_experiments(session: Session, user_id, *, status: str | None = None) -> list[Experiment]:
    """Newest start first, with their days."""
    query = (
        sa.select(Experiment)
        .options(selectinload(Experiment.days))
        .where(Experiment.user_id == as_uuid(user_id))
    )
    if status:
        query = query.where(Experiment.status == status)
    return list(session.scalars(query.order_by(Experiment.start_date.desc(),
                                               Experiment.created_at.desc())))


def update_experiment(session: Session, user_id, experiment_id, **fields) -> Experiment:
    """Change any of: title, action_text, hypothesis, target, planned_days_per_week,
    start_date, end_date, status, from_suggestion."""
    unknown = set(fields) - _EDITABLE
    if unknown:
        raise KeyError(", ".join(sorted(unknown)))
    if "status" in fields and fields["status"] not in EXPERIMENT_STATUSES:
        raise ValueError(fields["status"])
    experiment = get_experiment(session, user_id, experiment_id)
    for key, value in fields.items():
        setattr(experiment, key, value)
    session.flush()
    return experiment


def cancel_experiment(session: Session, user_id, experiment_id) -> Experiment:
    return update_experiment(session, user_id, experiment_id, status="cancelled")


def delete_experiment(session: Session, user_id, experiment_id) -> None:
    session.delete(get_experiment(session, user_id, experiment_id))
    session.flush()


def set_experiment_day(session: Session, user_id, experiment_id, day: date, done: bool) -> ExperimentDay:
    """Mark a day of the window as done (True) or not done (False)."""
    experiment = get_experiment(session, user_id, experiment_id)
    if not experiment.start_date <= day <= experiment.end_date:
        raise ValueError("day is outside the experiment")
    row = next((d for d in experiment.days if d.date == day), None)
    if row is None:
        row = ExperimentDay(date=day, done=done)
        experiment.days.append(row)
    else:
        row.done = done
    session.flush()
    return row


def active_experiments_due(session: Session, user_id, day: date) -> list[Experiment]:
    """Active experiments running on this day that are not marked done for it yet."""
    marked = sa.select(ExperimentDay.experiment_id).where(
        ExperimentDay.date == day, ExperimentDay.done.is_(True)
    )
    return list(
        session.scalars(
            sa.select(Experiment)
            .where(
                Experiment.user_id == as_uuid(user_id),
                Experiment.status == "active",
                Experiment.start_date <= day,
                Experiment.end_date >= day,
                Experiment.id.not_in(marked),
            )
            .order_by(Experiment.start_date)
        )
    )


# ------------------------------------------------------------------ result


def _compare(done_values: list[float], other_values: list[float]) -> dict:
    def mean(values):
        return round(sum(values) / len(values), 2) if values else None

    n_done, n_other = len(done_values), len(other_values)
    mood_done, mood_other = mean(done_values), mean(other_values)
    enough = n_done >= MIN_SAMPLE_DAYS and n_other >= MIN_SAMPLE_DAYS
    return {
        "n_done": n_done,
        "n_other": n_other,
        "mean_done": mood_done,
        "mean_other": mood_other,
        # only a number when both groups are big enough to say anything
        "difference": round(mood_done - mood_other, 2) if enough else None,
        "enough_data": enough,
    }


def experiment_result(session: Session, user_id, experiment_id, tz: str | None = None) -> dict:
    """Compare days the action was done with the other days of the window.

    Only days up to today count, and only days that have a value for the
    measure. Each measure: {"n_done", "n_other", "mean_done", "mean_other",
    "difference" (None unless enough_data), "enough_data"}. enough_data needs
    MIN_SAMPLE_DAYS days in each group; without it there is no conclusion.

    {"experiment_id", "target", "window": (start, end), "done_days", "total_days",
     "min_days": MIN_SAMPLE_DAYS, "target_result": measure of the target,
     "measures": {"mood_score": ..., "stress_level": ..., "sleep_hours": ...},
     "kind": "association"}
    """
    from .stats import _daily, _points

    experiment = get_experiment(session, user_id, experiment_id)
    last = min(experiment.end_date, today(tz))
    first = experiment.start_date
    window = [first + timedelta(days=i) for i in range(max(0, (last - first).days + 1))]
    done_days = {d.date for d in experiment.days if d.done}

    measures: dict[str, dict] = {}
    if window:
        start, end = range_bounds(first, last, tz)
        mood = {d["date"]: d["avg_mood"] for d in _daily(_points(session, user_id, start, end), tz)}
        factor_rows = {row.date: row for row in factors_range(session, user_id, first, last)}
    else:
        mood, factor_rows = {}, {}

    def values(getter):
        done, other = [], []
        for day in window:
            value = getter(day)
            if value is not None:
                (done if day in done_days else other).append(float(value))
        return _compare(done, other)

    names = ["mood_score", "stress_level", "sleep_hours"]
    if experiment.target not in names:
        names.append(experiment.target)
    for name in names:
        if name == "mood_score":
            measures[name] = values(mood.get)
        else:
            column = FACTOR_COLUMNS[name]
            measures[name] = values(
                lambda day, c=column: getattr(factor_rows[day], c) if day in factor_rows else None
            )

    return {
        "experiment_id": experiment.id,
        "target": experiment.target,
        "window": (first, experiment.end_date),
        "done_days": len(done_days & set(window)),
        "total_days": len(window),
        "min_days": MIN_SAMPLE_DAYS,
        "target_result": measures[experiment.target],
        "measures": measures,
        "kind": "association",
    }
