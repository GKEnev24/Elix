"""Thin routes over app.ai: analysis, summaries, recommendations, goals, chat."""

from flask import Blueprint

bp = Blueprint("ai_routes", __name__, url_prefix="/api")
