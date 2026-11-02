import os
from datetime import timedelta
from urllib.parse import unquote, urlsplit

from dotenv import load_dotenv


load_dotenv()


def _environment_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_PRODUCTION = APP_ENV == "production"

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY is required. Generate a new random key and set it "
        "in the environment or local .env file."
    )
if IS_PRODUCTION and (
    len(SECRET_KEY) < 32
    or SECRET_KEY.lower().startswith("replace-with")
):
    raise RuntimeError(
        "Production SECRET_KEY must be a randomly generated value "
        "of at least 32 characters."
    )

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is required. Configure a database connection "
        "in the environment or local .env file."
    )
if IS_PRODUCTION:
    database_parts = urlsplit(DATABASE_URL)
    if not database_parts.username or not database_parts.password:
        raise RuntimeError(
            "Production DATABASE_URL must use a dedicated database "
            "user with a non-empty password."
        )
    if unquote(database_parts.username).lower() == "root":
        raise RuntimeError(
            "Production DATABASE_URL must not use the MySQL root account."
        )

REDIS_URL = os.getenv("REDIS_URL", "").strip()
if IS_PRODUCTION and not REDIS_URL.startswith(
    ("redis://", "rediss://")
):
    raise RuntimeError(
        "Production requires REDIS_URL for shared rate-limit storage."
    )


class Config:
    APP_ENV = APP_ENV
    SECRET_KEY = SECRET_KEY
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DEBUG = (
        not IS_PRODUCTION
        and _environment_flag("FLASK_DEBUG", default=False)
    )

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = IS_PRODUCTION
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    SESSION_REFRESH_EACH_REQUEST = True

    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = IS_PRODUCTION
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_DURATION = timedelta(days=30)

    RATELIMIT_STORAGE_URI = (
        REDIS_URL if IS_PRODUCTION else (REDIS_URL or "memory://")
    )
    RATELIMIT_HEADERS_ENABLED = True
    RATELIMIT_STRATEGY = "moving-window"

    ENABLE_HSTS = (
        IS_PRODUCTION
        and _environment_flag("ENABLE_HSTS", default=False)
    )

    # Maximum uploaded file size: 20 MB.
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024

    APP_TIMEZONE = os.getenv(
        "APP_TIMEZONE",
        "Asia/Dhaka",
    )
    VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY")
    VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY")
    VAPID_SUBJECT = os.getenv("VAPID_SUBJECT")
