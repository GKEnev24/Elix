"""Statistics and the dashboard numbers."""

from flask import Blueprint, request
from flask_login import login_required

from app.extensions import db
from app.services import ai_bridge, views
from app.services.api import api_error, send

bp = Blueprint("stats", __name__, url_prefix="/api")

PERIODS = ("day", "week", "month")


def _period() -> str:
    period = request.args.get("period", "week")
    if period not in PERIODS:
        raise api_error("invalid_input", 400, {"period": "use day, week or month"})
    return period


@bp.get("/stats/overview")
@login_required
def overview():
    return send(views.stats_overview(_period()))


@bp.get("/stats/distribution")
@login_required
def distribution():
    return send(views.stats_distribution(_period()))


@bp.get("/stats/trend")
@login_required
def trend():
    period = _period()
    bucket = request.args.get("bucket", "day")
    if bucket not in ("day", "week"):
        raise api_error("invalid_input", 400, {"bucket": "use day or week"})
    return send(views.stats_trend(period, bucket))


@bp.get("/stats/compare-weeks")
@login_required
def compare_weeks():
    return send(views.stats_compare_weeks())


@bp.get("/stats/correlations")
@login_required
def correlations():
    return send(views.stats_correlations(_period()))


@bp.get("/dashboard")
@login_required
def dashboard():
    out = views.dashboard()
    db.session.commit()  # the privacy row may just have been created
    return send(out)


@bp.get("/insights")
@login_required
@ai_bridge.ai_limited
def insights():
    """Insight cards. The model may rephrase them only with AI consent; numbers come from code."""
    from app.schemas.stats import InsightsOut
    from app.services import insight_cards

    out = InsightsOut.model_validate(insight_cards.api_insights())
    db.session.commit()
    return send(out)
