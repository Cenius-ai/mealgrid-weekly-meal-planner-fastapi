"""Application configuration.

Every setting has a working default so a fresh clone boots with no `.env` file
present — the delivered artifact ships without one. A `.env` file, if it exists,
is read with stdlib parsing (no extra dependency) and never overrides variables
that are already exported in the real environment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Clearly-marked development fallback: used only when SECRET_KEY is not set.
# The CSRF cookie is HMAC-signed with this value; install.sh writes a random
# key into .env for real deployments.
DEV_SECRET_KEY = "cenius-dev-6b1f4c9a2d7e3058"


def _load_dotenv(path: Path) -> None:
    """Populate os.environ from a KEY=VALUE file, never overriding real env."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key:
            continue
        value = value.strip().strip('"').strip("'")
        if value and key not in os.environ:
            os.environ[key] = value


def _env(name: str, default: str) -> str:
    """Read an env var, treating an empty value as unset."""
    value = os.environ.get(name, "").strip()
    return value or default


def _env_flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    secret_key: str
    database_url: str
    port: int
    secure_cookies: bool
    debug: bool
    session_cookie: str = "mealgrid_session"
    csrf_cookie: str = "mealgrid_csrf"
    session_days: int = 14
    csrf_days: int = 30

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


def load_settings() -> Settings:
    _load_dotenv(BASE_DIR / ".env")
    return Settings(
        secret_key=_env("SECRET_KEY", DEV_SECRET_KEY),
        database_url=_env("DATABASE_URL", "sqlite:///./mealgrid.db"),
        port=_env_int("PORT", 8000),
        secure_cookies=_env_flag("SECURE_COOKIES", False),
        debug=_env_flag("DEBUG", False),
    )


settings = load_settings()
