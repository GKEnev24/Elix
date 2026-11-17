"""Mood Map data: emotion wheel, frequencies, changes over time."""

from flask import Blueprint

bp = Blueprint("moodmap", __name__, url_prefix="/api/moodmap")
