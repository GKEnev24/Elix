"""Daily factors such as sleep, school load and activity."""

from flask import Blueprint

bp = Blueprint("activities", __name__, url_prefix="/api/activities")
