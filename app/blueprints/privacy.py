"""Privacy settings, data export and data deletion."""

from flask import Blueprint

bp = Blueprint("privacy", __name__, url_prefix="/api/privacy")
