"""Password hashing, session tokens, CSRF helpers and a login rate limiter.

Passwords are PBKDF2-HMAC-SHA256 with a per-user random salt (stdlib only, per
the project's dependency budget). The same `hash_password` / `verify_password`
pair seeds the demo account and validates every sign-in — there is no second
hash path that could drift.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Optional

from .config import settings

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 260_000
_MIN_PASSWORD_LENGTH = 8


def hash_password(password: str) -> str:
    """Return `pbkdf2_sha256$iterations$salt$digest` for a plaintext password."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), _ITERATIONS)
    return f"{_ALGORITHM}${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time verification of a password against a stored hash."""
    try:
        algorithm, iterations, salt, digest_hex = stored.split("$", 3)
    except (AttributeError, ValueError):
        return False
    if algorithm != _ALGORITHM:
        return False
    try:
        rounds = int(iterations)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), rounds)
    return hmac.compare_digest(actual, expected)


_dummy_hash_cache: Optional[str] = None


def dummy_password_hash() -> str:
    """A throwaway hash so unknown emails cost the same time as real ones."""
    global _dummy_hash_cache
    if _dummy_hash_cache is None:
        _dummy_hash_cache = hash_password(secrets.token_hex(8))
    return _dummy_hash_cache


def password_is_long_enough(password: str) -> bool:
    return len(password or "") >= _MIN_PASSWORD_LENGTH


MIN_PASSWORD_LENGTH = _MIN_PASSWORD_LENGTH


def new_session_token() -> str:
    """Opaque, unguessable session identifier stored server-side."""
    return secrets.token_urlsafe(32)


def _sign(value: str) -> str:
    return hmac.new(settings.secret_key.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def issue_csrf_token() -> str:
    """A CSRF cookie value: random token plus an HMAC tag (double submit)."""
    token = secrets.token_urlsafe(24)
    return f"{token}.{_sign(token)}"


def csrf_token_is_valid(value: str) -> bool:
    if not value or "." not in value:
        return False
    token, _, signature = value.rpartition(".")
    if not token or not signature:
        return False
    return hmac.compare_digest(signature, _sign(token))


def csrf_matches(cookie_value: str, form_value: str) -> bool:
    """Both halves of the double-submit must be present, signed and identical."""
    if not cookie_value or not form_value:
        return False
    if not csrf_token_is_valid(cookie_value) or not csrf_token_is_valid(form_value):
        return False
    return hmac.compare_digest(cookie_value, form_value)


@dataclass
class _AttemptWindow:
    failures: int
    reset_at: float


class LoginRateLimiter:
    """Small in-process limiter for sign-in attempts (single instance app).

    Keyed per client IP, windowed, with a hard cap so credential stuffing cannot
    run unbounded. A successful sign-in clears the window for that IP.
    """

    def __init__(self, limit: int = 12, window_seconds: int = 300) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._windows: dict[str, _AttemptWindow] = {}
        self._lock = threading.Lock()

    def _prune(self, now: float) -> None:
        if len(self._windows) < 2048:
            return
        for key in [k for k, v in self._windows.items() if v.reset_at <= now]:
            self._windows.pop(key, None)

    def is_limited(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            self._prune(now)
            window = self._windows.get(key)
            if window is None or window.reset_at <= now:
                return False
            return window.failures >= self.limit

    def register_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            window = self._windows.get(key)
            if window is None or window.reset_at <= now:
                self._windows[key] = _AttemptWindow(failures=1, reset_at=now + self.window_seconds)
            else:
                window.failures += 1

    def clear(self, key: str) -> None:
        with self._lock:
            self._windows.pop(key, None)


login_limiter = LoginRateLimiter()
