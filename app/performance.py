"""Response compression and caching.

- HTML, JSON, CSS, JS and SVG are sent compressed (brotli or gzip).
- Static files linked with url_for("static", ...) get a ?v=<content hash>
  and are cached for a year; a changed file gets a new hash, so a new URL.
  Without ?v= (e.g. module imports inside scripts) the browser revalidates
  them on every use with ETag / If-None-Match (a cheap 304 when unchanged).
- Pages and API answers carry user data: `private, no-store`, never kept by
  a shared cache.
"""

from __future__ import annotations

import hashlib
import os
from functools import lru_cache

from flask import Flask, request
from flask_compress import Compress

compress = Compress()

ONE_YEAR = 60 * 60 * 24 * 365
# app files served from the site root (PWA); the same for every visitor
PUBLIC_ROOT_FILES = {"/manifest.webmanifest", "/sw.js", "/offline"}
SHORT = 300


@lru_cache(maxsize=1024)
def _file_hash(path: str, mtime: float) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()[:12]


def static_version(app: Flask, filename: str) -> str | None:
    path = os.path.join(app.static_folder or "", filename)
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return None
    return _file_hash(path, mtime)


def init_app(app: Flask) -> None:
    app.config.setdefault(
        "COMPRESS_MIMETYPES",
        [
            "text/html",
            "text/css",
            "text/javascript",
            "application/javascript",
            "application/json",
            "image/svg+xml",
        ],
    )
    app.config.setdefault("COMPRESS_ALGORITHM", ["br", "gzip"])
    app.config.setdefault("COMPRESS_LEVEL", 6)
    app.config.setdefault("COMPRESS_BR_LEVEL", 5)
    app.config.setdefault("COMPRESS_MIN_SIZE", 500)
    # static responses carry an ETag; conditional requests answer 304
    app.config.setdefault("SEND_FILE_MAX_AGE_DEFAULT", SHORT)
    compress.init_app(app)

    @app.url_defaults
    def add_static_version(endpoint, values):
        if endpoint == "static" and "filename" in values and "v" not in values:
            version = static_version(app, values["filename"])
            if version:
                values["v"] = version

    @app.after_request
    def cache_headers(response):
        if request.path.startswith("/static/"):
            if request.args.get("v") and response.status_code == 200:
                response.headers["Cache-Control"] = f"public, max-age={ONE_YEAR}, immutable"
            else:
                # unversioned (modules imported from scripts): ask every time, 304 when unchanged,
                # so a new page script never runs with an old imported module
                response.headers["Cache-Control"] = "public, no-cache, must-revalidate"
            return response
        if request.path in PUBLIC_ROOT_FILES:
            return response  # set by the route itself; these hold no user data
        # anything else may hold one person's data
        response.headers["Cache-Control"] = "private, no-store"
        response.headers.setdefault("Pragma", "no-cache")
        response.vary.add("Cookie")
        return response
