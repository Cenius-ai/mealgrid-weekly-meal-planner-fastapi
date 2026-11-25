"""Request-side helpers: current user, CSRF verification, safe redirects."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request
from starlette.datastructures import FormData

from .config import settings
from .security import csrf_matches


@dataclass(frozen=True)
class CurrentUser:
    """The signed-in principal, detached from any ORM session."""

    id: int
    email: str
    display_name: str
    household_id: int


class LoginRequired(Exception):
    """Raised by page handlers when no session is present."""

    def __init__(self, next_url: str = "/") -> None:
        self.next_url = next_url
        super().__init__("login required")


class CsrfFailure(Exception):
    """Raised when a POST's form token does not match its cookie."""


def client_key(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def safe_next(raw: str | None, default: str = "/") -> str:
    """Only allow same-origin absolute paths as post-login destinations."""
    if not raw:
        return default
    value = str(raw).strip()
    if not value.startswith("/") or value.startswith("//") or "\\" in value:
        return default
    return value


def require_user(request: Request) -> CurrentUser:
    """Page-level auth gate: a signed-out visitor is sent to the sign-in page."""
    user: CurrentUser | None = getattr(request.state, "user", None)
    if user is None:
        query = request.url.query
        target = request.url.path + (f"?{query}" if query else "")
        raise LoginRequired(target)
    return user


async def verified_form(request: Request) -> FormData:
    """Parse the submitted form and enforce the double-submit CSRF token."""
    form = await request.form()
    cookie_value = request.cookies.get(settings.csrf_cookie, "")
    form_value = str(form.get("csrf_token", ""))
    if not csrf_matches(cookie_value, form_value):
        raise CsrfFailure()
    return form
