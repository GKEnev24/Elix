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


def error_response(code: str, message: str, status: int):
    return jsonify({"error": code, "message": message}), status


def _is_api_request() -> bool:
    return request.path.startswith("/api/")


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        return error_response(err.code, err.message, err.status)

    @app.errorhandler(CSRFError)
    def handle_csrf(err: CSRFError):
        if _is_api_request():
            return error_response("csrf_failed", err.description, 400)
        return err

    @app.errorhandler(HTTPException)
    def handle_http(err: HTTPException):
        if not _is_api_request():
            return err
        code = (err.name or "error").lower().replace(" ", "_")
        return error_response(code, err.description or err.name, err.code or 500)

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        # never put the exception text in the answer, it can hold private data
        app.logger.exception("unhandled error on %s", request.path)
        if _is_api_request():
            return error_response("server_error", "Something went wrong.", 500)
        raise err
