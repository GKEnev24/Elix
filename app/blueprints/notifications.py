"""Reminder settings and in-app notifications."""

from flask import Blueprint

bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")
