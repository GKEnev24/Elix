"""Progress report as PDF."""

from datetime import timedelta

from flask import Blueprint, Response, request
from flask_login import current_user, login_required

from app.extensions import db
from app.repositories import emotions as emotions_repo
from app.repositories import stats as stats_repo
from app.repositories._common import range_bounds
from app.services import insights
from app.services.api import api_error, user_id
from app.services.periods import local_today, user_tz
from app.services.report import build_pdf

bp = Blueprint("reports", __name__, url_prefix="/api/reports")

PERIOD_DAYS = {"week": 7, "month": 30, "quarter": 90}


def _locale() -> str:
    try:
        from app.i18n import get_locale

        return get_locale()
    except ImportError:
        return "bg"


@bp.get("/progress.pdf")
@login_required
def progress_pdf():
    period = request.args.get("period", "month")
    if period not in PERIOD_DAYS:
        raise api_error("invalid_input", 400, {"period": "use week, month or quarter"})
    last = local_today()
    first = last - timedelta(days=PERIOD_DAYS[period] - 1)
    tz = user_tz()
    start, end = range_bounds(first, last, tz)

    counts = stats_repo.total_entries(db.session, user_id(), start, end)
    summary = stats_repo.period_summary(db.session, user_id(), start, end)
    data = {
        "name": current_user.display_name,
        "first": first,
        "last": last,
        "journal": counts["journal"],
        "checkins": counts["moods"],
        "avg_mood": summary["avg_mood"],
        "streak": insights.streak_days(),
        "emotions": [
            (e["key"], e["count"], e["avg_intensity"])
            for e in stats_repo.emotion_frequency(db.session, user_id(), start, end)
        ],
        "custom_names": {
            e.key: e.label for e in emotions_repo.list_emotions(db.session, user_id()) if not e.is_builtin
        },
        "weekdays": [w["avg_mood"] for w in stats_repo.weekday_averages(db.session, user_id(), start, end, tz)],
        "weeks": [(w["week_start"], w["avg_mood"]) for w in stats_repo.weekly_trend(db.session, user_id(), start, end, tz)],
        "triggers": [(t["key"], t["count"], t["avg_mood"]) for t in stats_repo.trigger_mood(db.session, user_id(), start, end)],
        "correlations": [(c.factor, c.r, c.strength, c.direction) for c in insights.correlations(first, last)],
    }
    pdf = build_pdf(data, _locale())
    return Response(
        pdf,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="elix-report-{last.isoformat()}.pdf"',
            "Cache-Control": "no-store",
        },
    )
