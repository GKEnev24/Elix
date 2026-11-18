import importlib
import os
import importlib.util
import uuid
from urllib.parse import urlencode

from flask import Flask, jsonify, redirect, request

from .config import Config
from .errors import error_response, register_error_handlers
from .extensions import csrf, db, limiter, login_manager, migrate


class _OfflineModel:
    """Stand-in model client for tests: every call fails as if Ollama were not running."""

    def chat_json(self, messages, schema):
        from app.ai import ModelUnavailable

        raise ModelUnavailable("the model is switched off in tests")

    chat_text = chat_json


def create_app(config_object: type | object = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)

    # production checks, proxy headers, allowed hosts; refuses to start with unsafe settings
    from . import security

    security.init_app(app)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)
    login_manager.init_app(app)
    # a stolen "remember me" cookie from another browser does not restore a full session
    login_manager.session_protection = "strong"

    # make the models known to SQLAlchemy and Alembic once they exist
    if importlib.util.find_spec("app.models") is not None:
        importlib.import_module("app.models")

    # `flask seed` and `flask seed --reset-demo`
    if importlib.util.find_spec("app.seed") is not None:
        importlib.import_module("app.seed").register_cli(app)

    # translations: registers t(), get_locale() and friends as Jinja globals
    if importlib.util.find_spec("app.i18n") is not None:
        i18n = importlib.import_module("app.i18n")
        if hasattr(i18n, "init_app"):
            i18n.init_app(app)

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/api/"):
            from app.services.messages import message

            return error_response("login_required", message("login_required"), 401)
        return redirect("/login?" + urlencode({"next": request.path}))

    @login_manager.user_loader
    def load_user(user_id: str):
        # ids are uuids; a broken id in an old cookie just means signed out
        try:
            from app.models import User

            return db.session.get(User, uuid.UUID(user_id))
        except (ImportError, ValueError):
            return None

    from .blueprints import ALL_BLUEPRINTS

    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)

    register_error_handlers(app)

    # compression, long caching of versioned static files, no caching of pages
    from . import performance

    performance.init_app(app)

    # Tests never reach the real model (it takes graphics memory): unless ELIX_LIVE_AI is set,
    # a test app answers every model call with "unavailable". Tests put in a fake client.
    if app.config.get("TESTING") and not os.environ.get("ELIX_LIVE_AI"):
        app.extensions.setdefault("elix_ai_client", _OfflineModel())

    # reminders in the background, only with SCHEDULER_ENABLED=1
    from .services.reminders import start_scheduler

    start_scheduler(app)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=(), interest-cohort=()"
        )
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if app.config.get("PRODUCTION"):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        # answers of the API hold private data: never keep them in a shared or browser cache
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers.setdefault("Pragma", "no-cache")
        # scripts only from /static; styles also inline, colours are set from scripts
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        )
        return response

    return app
