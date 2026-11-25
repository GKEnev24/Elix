"""Experiments: suggestions from a fixed, checked list (no model call), and honest results."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app import ai
from app.ai.experiments import CATALOGUE
from app.extensions import db
from app.models.catalog import EXPERIMENT_TARGETS
from app.repositories import NotFound
from app.repositories import experiments as experiments_repo
from app.repositories import factors as factors_repo
from app.repositories import journal as journal_repo
from app.schemas.experiments import (
    ExperimentDayOut,
    ExperimentOut,
    ExperimentResultOut,
    ExperimentsOut,
    ExperimentSuggestion,
    GroupOut,
)

from . import ai_bridge
from .api import api_error, user_id
from .periods import local_today, user_tz

STATUS_OUT = {"active": "active", "draft": "active", "done": "done", "cancelled": "stopped"}
LOOKBACK_DAYS = 30


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


def _target(metric: str) -> str:
    return metric if metric in EXPERIMENT_TARGETS else "mood_score"


def suggestions() -> list[ExperimentSuggestion]:
    """2-3 small experiments that fit the user's patterns. Instant: counts only, no model."""
    end = datetime.now(UTC)
    entries = journal_repo.entries_between(db.session, user_id(), end - timedelta(days=LOOKBACK_DAYS), end)
    patterns = ai.find_patterns([ai_bridge.entry_input(e) for e in entries]) if entries else None
    today = local_today()
    factors = factors_repo.factors_range(db.session, user_id(), today - timedelta(days=LOOKBACK_DAYS), today)
    running = {e.title for e in experiments_repo.list_experiments(db.session, user_id(), status="active")}
    out = []
    for item in ai.suggest_experiments(patterns, factors, _locale()):
        if item.title in running:
            continue
        out.append(
            ExperimentSuggestion(
                key=item.id, title=item.title, description=item.description, why=item.why,
                factor=item.factor, days=item.days, days_per_week=item.days_per_week,
            )
        )
    return out


def get_row(experiment_id: str):
    try:
        return experiments_repo.get_experiment(db.session, user_id(), experiment_id)
    except (NotFound, ValueError):
        raise api_error("not_found", 404) from None


def _finish_past(rows) -> None:
    """An active experiment whose last day has passed is done."""
    today = local_today()
    changed = False
    for row in rows:
        if row.status == "active" and row.end_date < today:
            experiments_repo.update_experiment(db.session, user_id(), row.id, status="done")
            changed = True
    if changed:
        db.session.commit()


def _five(value: float | None) -> float | None:
    """Mood -2..2 onto the 1-5 check-in scale."""
    return None if value is None else round(value + 3, 2)


def _metric_name(target: str) -> str:
    """What the result sentence calls the watched measure: a key the wording knows, or a translated name."""
    from app.ai.experiments import METRIC_NAMES

    if target == "mood_score":
        return "mood"
    if target in METRIC_NAMES.get(_locale(), {}):
        return target
    try:
        from app.i18n import t as translate

        name = translate(f"emotions.factor.{target}", locale=_locale())
    except ImportError:
        return target
    if name == f"emotions.factor.{target}":
        return target
    return name[:1].lower() + name[1:]  # it sits in the middle of a sentence


def result(row) -> ExperimentResultOut:
    data = experiments_repo.experiment_result(db.session, user_id(), row.id, user_tz())
    target = data["target_result"]
    mood = data["measures"].get("mood_score", target)
    text = ai.phrase_experiment_result(
        {
            "id": row.title,  # the stored title is used in the wording
            "metric": _metric_name(row.target),
            "n_with": target["n_done"],
            "n_without": target["n_other"],
            "difference": target["difference"],
            "min_days": data["min_days"],
            "enough_data": target["enough_data"],
        },
        _locale(),
    )
    return ExperimentResultOut.model_validate(
        {
            "enough_data": target["enough_data"],
            "days_needed": data["min_days"],
            "with": GroupOut(count=mood["n_done"], avg_mood=_five(mood["mean_done"])),
            "without": GroupOut(count=mood["n_other"], avg_mood=_five(mood["mean_other"])),
            "metric": row.target,
            "difference": target["difference"],
            "text": text.text,
        }
    )


def experiment_out(row) -> ExperimentOut:
    today = local_today()
    done = {d.date for d in row.days if d.done}
    days = []
    day = row.start_date
    while day <= row.end_date:
        days.append(ExperimentDayOut(date=day, done=day in done, future=day > today))
        day += timedelta(days=1)
    return ExperimentOut(
        id=row.id, title=row.title, description=row.action_text,
        status=STATUS_OUT.get(row.status, "active"), target=row.target,
        start_date=row.start_date, end_date=row.end_date, days=days, result=result(row),
    )


def overview() -> ExperimentsOut:
    _finish_past(experiments_repo.list_experiments(db.session, user_id()))
    rows = experiments_repo.list_experiments(db.session, user_id())
    active = [experiment_out(r) for r in rows if STATUS_OUT.get(r.status) == "active"]
    finished = [experiment_out(r) for r in rows if STATUS_OUT.get(r.status) != "active"]
    return ExperimentsOut(suggestions=suggestions(), active=active, done=finished)


def start(key: str):
    if key not in CATALOGUE:
        raise api_error("invalid_input", 400, {"suggestion": "unknown suggestion"})
    metric, per_week, texts = CATALOGUE[key]
    title, action = texts.get(_locale()) or texts["en"]
    today = local_today()
    return experiments_repo.create_experiment(
        db.session, user_id(), title=title, action_text=action, start_date=today,
        end_date=today + timedelta(days=6), target=_target(metric),
        planned_days_per_week=per_week, from_suggestion=True,
    )
