"""Register, login, logout and password reset."""

from flask import Blueprint

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
