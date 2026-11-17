"""Small helpers every JSON route uses: read and check input, send output."""

from __future__ import annotations

import uuid
from typing import TypeVar

from flask import jsonify, request
from flask_login import current_user
from pydantic import BaseModel, ValidationError

from app.errors import ApiError

from .messages import message

M = TypeVar("M", bound=BaseModel)


def api_error(code: str, status: int = 400, fields: dict[str, str] | None = None) -> ApiError:
    err = ApiError(code, message(code), status)
    err.fields = fields
    return err


def _fields(exc: ValidationError) -> dict[str, str]:
    out: dict[str, str] = {}
    for problem in exc.errors():
        name = ".".join(str(part) for part in problem["loc"]) or "body"
        out.setdefault(name, problem["msg"])
    return out


def validate(model: type[M], data) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise api_error("invalid_input", 400, _fields(exc)) from None


def body(model: type[M]) -> M:
    """The JSON body checked against `model`. An empty body counts as {}."""
    if not request.data:
        return validate(model, {})
    data = request.get_json(silent=True)
    if data is None:
        raise api_error("invalid_json", 400)
    return validate(model, data)


def query(model: type[M]) -> M:
    """The query string checked against `model`; empty values are ignored."""
    data = {key: value for key, value in request.args.items() if value != ""}
    return validate(model, data)


def send(model: BaseModel, status: int = 200):
    return jsonify(model.model_dump(mode="json", by_alias=False)), status


def user_id() -> uuid.UUID:
    """Id of the signed-in user; the route must be @login_required."""
    return current_user.id
