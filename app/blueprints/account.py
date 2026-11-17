"""Profile, change password, delete account."""

from flask import Blueprint

bp = Blueprint("account", __name__, url_prefix="/api/account")
