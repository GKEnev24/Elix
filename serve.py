"""Production server: `python serve.py`.

Uses waitress, which runs on Windows. The Flask development server
(`flask run`) is only for working on the code, never for other devices.
HOST and PORT come from .env: in production the default is 0.0.0.0:5000,
otherwise 127.0.0.1:5000 (this computer only).
"""

import logging
import os

from waitress import serve

from app import create_app

app = create_app()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    host = app.config["HOST"]
    port = app.config["PORT"]
    proxies = app.config["TRUSTED_PROXIES"]
    mode = "production" if app.config["PRODUCTION"] else "development"
    app.logger.warning("Elix (%s) on http://%s:%s, trusted proxies: %s", mode, host, port, proxies)
    # load the model in the background, so the first AI request does not wait ~20 s
    try:
        from app import ai

        ai.start_warm_up()
    except Exception:  # the site works without the model
        app.logger.warning("AI warm-up could not start; the model loads on first use")
    serve(
        app,
        host=host,
        port=port,
        # AI requests can take a while; enough threads that pages stay quick meanwhile
        threads=int(os.environ.get("WAITRESS_THREADS", "8")),
        connection_limit=200,
        channel_timeout=120,
        # the request body limit (1 MB) is also enforced by Flask
        max_request_body_size=2 * 1024 * 1024,
        # X-Forwarded-* headers are read once, by ProxyFix in app/security.py (TRUSTED_PROXIES)
        ident="Elix",
    )
