from flask import Flask, jsonify, request
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """Raise inside an /api route to answer with {"error": code, "message": text}."""

    def __init__(self, code: str, message: str = "", status: int = 400):
        super().__init__(code)
        self.code = code
        self.message = message or code
        self.status = status
        self.fields: dict[str, str] | None = None
        self.retry_after: int | None = None  # seconds, for 429 answers


def error_response(code: str, message: str, status: int, fields: dict | None = None):
    payload = {"error": code, "message": message}
    if fields:
        payload["fields"] = fields
    return jsonify(payload), status


def _text(code: str, fallback: str) -> str:
    try:
        from app.services.messages import MESSAGES, message
    except ImportError:
        return fallback
    return message(code) if code in MESSAGES else fallback


def _is_api_request() -> bool:
    return request.path.startswith("/api/")


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        response, status = error_response(err.code, err.message, err.status, err.fields)
        if err.retry_after:
            payload = response.get_json()
            payload["retry_after"] = err.retry_after
            response = jsonify(payload)
            response.headers["Retry-After"] = str(err.retry_after)
        return response, status

    @app.errorhandler(429)
    def handle_rate_limit(err):
        if _is_api_request():
            return error_response("rate_limited", _text("rate_limited", "Too many requests."), 429)
        return err

    @app.errorhandler(CSRFError)
    def handle_csrf(err: CSRFError):
        if _is_api_request():
            return error_response("csrf_failed", err.description, 400)
        return err

    def page_error(status: int, fallback):
        """The error page from templates/error.html, rendered on the server; Werkzeug's page if it is missing."""
        from flask import render_template
        from jinja2 import TemplateNotFound

        try:
            return render_template("error.html", code=status), status
        except TemplateNotFound:
            return fallback
        except Exception:  # the error page itself must never fail
            app.logger.exception("error page could not be rendered")
            return fallback

    @app.errorhandler(HTTPException)
    def handle_http(err: HTTPException):
        if not _is_api_request():
            if err.code and err.code >= 400 and err.code not in (401,):
                return page_error(err.code, err)
            return err
        code = (err.name or "error").lower().replace(" ", "_")
        return error_response(code, _text(code, err.description or err.name), err.code or 500)

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        # never put the exception text in the answer, it can hold private data
        app.logger.exception("unhandled error on %s", request.path)
        if _is_api_request():
            return error_response("server_error", _text("server_error", "Something went wrong."), 500)
        from werkzeug.exceptions import InternalServerError

        return page_error(500, InternalServerError())
