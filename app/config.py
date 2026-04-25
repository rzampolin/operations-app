from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def _require_env(key: str) -> str:
    val = os.environ.get(key)
    if not val:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return val


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


@dataclass(frozen=True)
class Settings:
    # Database
    database_url: str = field(default_factory=lambda: _require_env("DATABASE_URL"))
    database_url_sync: str = field(
        default_factory=lambda: _env(
            "DATABASE_URL_SYNC",
            _env("DATABASE_URL", "").replace("+asyncpg", "+psycopg2"),
        )
    )

    # App
    app_url: str = field(default_factory=lambda: _env("APP_URL", "http://localhost:8000"))
    secret_key: str = field(default_factory=lambda: _require_env("SECRET_KEY"))
    env: str = field(default_factory=lambda: _env("ENV", "development"))
    debug: bool = field(
        default_factory=lambda: _env("DEBUG", "false").lower() in ("true", "1", "yes")
    )

    # Encryption
    token_encryption_key: str = field(default_factory=lambda: _require_env("TOKEN_ENCRYPTION_KEY"))

    # Google OAuth
    google_client_id: str = field(default_factory=lambda: _env("GOOGLE_CLIENT_ID", ""))
    google_client_secret: str = field(default_factory=lambda: _env("GOOGLE_CLIENT_SECRET", ""))
    google_oauth_mode: str = field(default_factory=lambda: _env("GOOGLE_OAUTH_MODE", "self_hosted"))

    # Session
    session_cookie_name: str = field(
        default_factory=lambda: _env("SESSION_COOKIE_NAME", "clientflow_session")
    )
    session_max_age: int = field(
        default_factory=lambda: int(_env("SESSION_MAX_AGE_SECONDS", "2592000"))
    )

    # Rate limiting
    rate_limit_auth: str = field(default_factory=lambda: _env("RATE_LIMIT_AUTH", "5/minute"))
    rate_limit_api: str = field(default_factory=lambda: _env("RATE_LIMIT_API", "60/minute"))

    @property
    def is_production(self) -> bool:
        return self.env == "production"


settings = Settings()
