import os
from datetime import timedelta

from dotenv import load_dotenv
from sqlalchemy.pool import StaticPool

load_dotenv()


def _flag(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "postgresql+psycopg://postgres@localhost:5432/elix"
    )
    # PostgreSQL pool: one steady connection per waitress thread plus one spare,
    # short waits, stale ones replaced. pool_size + max_overflow stays below the
    # app role's connection limit (30).
    WAITRESS_THREADS = int(os.environ.get("WAITRESS_THREADS", "8"))
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
        "pool_size": int(os.environ.get("DB_POOL_SIZE", str(WAITRESS_THREADS + 1))),
        "max_overflow": int(os.environ.get("DB_MAX_OVERFLOW", "5")),
        "pool_timeout": 10,
    }

    OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "gemma3:4b")

    # APP_ENV=production: for a server other devices can reach. app/security.py
    # then checks the settings at start-up and refuses to run with unsafe ones.
    PRODUCTION = os.environ.get("APP_ENV", "development") == "production"

    # where serve.py listens; reachable from other devices only in production
    HOST = os.environ.get("HOST") or ("0.0.0.0" if PRODUCTION else "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))

    # how many reverse proxies (Caddy, Cloudflare Tunnel...) stand in front; 0 = none
    TRUSTED_PROXIES = int(os.environ.get("TRUSTED_PROXIES", "0"))
    # the address people type, e.g. https://elix.example.com; used for links in emails
    PUBLIC_URL = (os.environ.get("PUBLIC_URL") or "").rstrip("/") or None
    # comma-separated host names this server answers to; empty = any
    ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
    # ONLY for plain-HTTP use inside a home network: cookies without the Secure flag
    ALLOW_INSECURE_COOKIES = _flag("ELIX_ALLOW_INSECURE_COOKIES", False)
    # the seeded demo account can sign in on a production server only when this is set
    ENABLE_DEMO = _flag("ELIX_ENABLE_DEMO", False)

    # AI calls run on the local model: limits per user and a cap on parallel calls
    AI_MAX_CONCURRENT = int(os.environ.get("AI_MAX_CONCURRENT", "2"))
    AI_QUEUE_WAIT_SECONDS = float(os.environ.get("AI_QUEUE_WAIT_SECONDS", "20"))
    AI_RATE_LIMIT = os.environ.get("AI_RATE_LIMIT", "10 per minute; 120 per day")

    # failed sign-ins for one email before it is locked for a while
    LOGIN_MAX_FAILURES = int(os.environ.get("LOGIN_MAX_FAILURES", "5"))
    LOGIN_LOCK_MINUTES = int(os.environ.get("LOGIN_LOCK_MINUTES", "15"))

    SESSION_COOKIE_NAME = "elix_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Secure in production; app/security.py sets the final value
    SESSION_COOKIE_SECURE = PRODUCTION
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = PRODUCTION
    REMEMBER_COOKIE_DURATION = timedelta(days=30)
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)

    # the token is sent in the X-CSRFToken header and does not expire with time
    WTF_CSRF_TIME_LIMIT = None

    RATELIMIT_STORAGE_URI = "memory://"
    RATELIMIT_HEADERS_ENABLED = True
    # counts the last 60 seconds, so attempts cannot be doubled around a minute boundary
    RATELIMIT_STRATEGY = "moving-window"
    # a ceiling for every route, per client address
    RATELIMIT_DEFAULT = os.environ.get("RATELIMIT_DEFAULT", "600 per minute")

    # password reset mail; without MAIL_SERVER the link is printed to the console
    MAIL_SERVER = os.environ.get("MAIL_SERVER")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
    MAIL_USE_TLS = _flag("MAIL_USE_TLS", True)
    MAIL_FROM = os.environ.get("MAIL_FROM", "Elix <no-reply@elix.local>")

    SCHEDULER_ENABLED = _flag("SCHEDULER_ENABLED", False)

    MAX_CONTENT_LENGTH = 1024 * 1024  # 1 MB is plenty for JSON bodies


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test"
    # tests never pick these up from the machine's .env
    PRODUCTION = False
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    TRUSTED_PROXIES = 0
    PUBLIC_URL = None
    ALLOWED_HOSTS: list[str] = []
    ALLOW_INSECURE_COOKIES = False
    ENABLE_DEMO = False
    AI_MAX_CONCURRENT = 2
    AI_QUEUE_WAIT_SECONDS = 1.0
    SQLALCHEMY_DATABASE_URI = os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:")
    # one shared connection, so every request of a test sees the same in-memory database
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
        if SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {}
    )
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    SESSION_COOKIE_SECURE = False
    SCHEDULER_ENABLED = False
