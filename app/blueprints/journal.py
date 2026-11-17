"""Journal entries with search and filters."""

from flask import Blueprint

bp = Blueprint("journal", __name__, url_prefix="/api/journal")
