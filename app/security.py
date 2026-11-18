"""Settings that matter once other devices can reach the server.

`init_app` runs from the app factory. In production it refuses to start with
unsafe settings instead of running with them.
"""

from __future__ import annotations

from flask import Flask, abort, request
from werkzeug.middleware.proxy_fix import ProxyFix

DEFAULT_SECRETS = {"", "change-me", "dev-only-change-me", "secret", "test"}
MIN_SECRET_LENGTH = 32


class UnsafeConfig(RuntimeError):
    """The server must not start like this."""


def check_production(app: Flask) -> None:
    config = app.config
    secret = config.get("SECRET_KEY") or ""
    if secret in DEFAULT_SECRETS or len(secret) < MIN_SECRET_LENGTH:
        raise UnsafeConfig(
            "APP_ENV=production needs a SECRET_KEY of at least 32 random characters in .env. "
            'Make one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )


def init_app(app: Flask) -> None:
    config = app.config

    if config.get("PRODUCTION"):
        check_production(app)
        # never the debugger or reloader on a server others can reach
        app.debug = False
        config["DEBUG"] = False
        config["PROPAGATE_EXCEPTIONS"] = False
        secure = not config.get("ALLOW_INSECURE_COOKIES")
        config["SESSION_COOKIE_SECURE"] = secure
        config["REMEMBER_COOKIE_SECURE"] = secure
        if not secure:
            app.logger.warning(
                "!!! ELIX_ALLOW_INSECURE_COOKIES=1: sign-in cookies are sent over plain HTTP. "
                "Use this only inside your home network, never through a router port-forward "
                "to the internet. Put HTTPS (Caddy or a Cloudflare Tunnel) in front instead. !!!"
            )
    elif config.get("ALLOW_INSECURE_COOKIES"):
        app.logger.info("ELIX_ALLOW_INSECURE_COOKIES has no effect outside production")

    proxies = int(config.get("TRUSTED_PROXIES") or 0)
    if proxies > 0:
        # request.remote_addr, scheme and host come from X-Forwarded-* of that many proxies
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxies, x_proto=proxies, x_host=proxies, x_port=proxies)

    allowed = config.get("ALLOWED_HOSTS") or []
    if allowed:
        names = {h.lower() for h in allowed}

        @app.before_request
        def check_host():
            host = (request.host or "").split(":")[0].lower()
            if host not in names:
                abort(400)


def public_url() -> str:
    """Base address for absolute links, such as the one in the password reset email."""
    from flask import current_app

    return current_app.config.get("PUBLIC_URL") or request.host_url.rstrip("/")
