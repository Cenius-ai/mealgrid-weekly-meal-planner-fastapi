"""Sign up, sign in and sign out.

Passwords are hashed with the single PBKDF2 helper in `app.security` — the same
function the demo seed uses — and the session is an opaque token in the
`sessions` table. Sign-in failures never reveal whether an account exists.
"""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import client_key, safe_next, verified_form
from ..models import Household, User
from ..security import (
    MIN_PASSWORD_LENGTH,
    dummy_password_hash,
    hash_password,
    login_limiter,
    password_is_long_enough,
    verify_password,
)
from ..seed import seed_new_household
from ..sessions import create_session, destroy_session, session_cookie_kwargs
from ..templating import render

router = APIRouter()

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
MAX_DISPLAY_NAME = 80
MAX_EMAIL = 254

WRONG_CREDENTIALS = "Email or password is incorrect"


def _login_context(email: str = "", next_url: str = "/", **extra) -> dict:
    context = {
        "email": email,
        "errors": {},
        "next_url": next_url,
        "page_title": "Sign in \u2014 Mealgrid",
        "nav_active": "",
    }
    context.update(extra)
    return context


@router.get("/login")
def login_page(request: Request, next: str | None = None) -> Response:
    if getattr(request.state, "user", None) is not None:
        return RedirectResponse("/", status_code=303)
    return render(request, "login.html", **_login_context(next_url=safe_next(next)))


@router.post("/login")
async def login_submit(request: Request, db: Session = Depends(get_db)) -> Response:
    form = await verified_form(request)
    email = str(form.get("email", "")).strip().lower()
    password = str(form.get("password", ""))
    next_url = safe_next(str(form.get("next", "/")))

    errors: dict[str, str] = {}
    if not email:
        errors["email"] = "Please enter your email address"
    if not password:
        errors["password"] = "Please enter your password"
    if errors:
        return render(request, "login.html", status_code=400, **_login_context(email, next_url, errors=errors))

    if login_limiter.is_limited(client_key(request)):
        return render(
            request,
            "login.html",
            status_code=429,
            **_login_context(
                email,
                next_url,
                form_error="Too many sign-in attempts. Please wait a few minutes and try again.",
            ),
        )

    user = db.execute(select(User).where(func.lower(User.email) == email)).scalars().first()
    # Always run one PBKDF2 verification so a missing account costs the same time.
    stored_hash = user.password_hash if user is not None else dummy_password_hash()
    password_ok = verify_password(password, stored_hash)

    if user is None or not password_ok:
        login_limiter.register_failure(client_key(request))
        return render(request, "login.html", **_login_context(email, next_url, form_error=WRONG_CREDENTIALS))

    token = create_session(db, user)
    db.commit()
    login_limiter.clear(client_key(request))

    response = RedirectResponse(next_url, status_code=303)
    response.set_cookie(value=token, **session_cookie_kwargs())
    return response


def _signup_context(display_name: str = "", email: str = "", **extra) -> dict:
    context = {
        "display_name": display_name,
        "email": email,
        "errors": {},
        "page_title": "Create your account \u2014 Mealgrid",
        "nav_active": "",
    }
    context.update(extra)
    return context


@router.get("/signup")
def signup_page(request: Request) -> Response:
    if getattr(request.state, "user", None) is not None:
        return RedirectResponse("/", status_code=303)
    return render(request, "signup.html", **_signup_context())


@router.post("/signup")
async def signup_submit(request: Request, db: Session = Depends(get_db)) -> Response:
    form = await verified_form(request)
    display_name = " ".join(str(form.get("display_name", "")).split())
    email = str(form.get("email", "")).strip().lower()
    password = str(form.get("password", ""))

    errors: dict[str, str] = {}
    if not display_name:
        errors["display_name"] = "Please enter your name"
    elif len(display_name) > MAX_DISPLAY_NAME:
        errors["display_name"] = f"Please keep your name to {MAX_DISPLAY_NAME} characters or fewer"

    if not email:
        errors["email"] = "Please enter your email address"
    elif len(email) > MAX_EMAIL or not EMAIL_PATTERN.match(email):
        errors["email"] = "Please enter a valid email address"
    elif db.execute(select(User.id).where(func.lower(User.email) == email)).scalars().first() is not None:
        errors["email"] = "That email is already registered"

    if not password:
        errors["password"] = "Please choose a password"
    elif not password_is_long_enough(password):
        errors["password"] = f"Password must be at least {MIN_PASSWORD_LENGTH} characters"

    if errors:
        return render(
            request,
            "signup.html",
            status_code=400,
            **_signup_context(display_name, email, errors=errors),
        )

    household = Household(name=f"{display_name}'s household"[:120])
    db.add(household)
    db.flush()

    user = User(
        email=email,
        display_name=display_name,
        password_hash=hash_password(password),
        household_id=household.id,
    )
    db.add(user)
    db.flush()

    # A brand-new household starts with the starter meal library so the very
    # first visit can plan a meal (its week and pantry start empty by design).
    seed_new_household(db, household.id)

    token = create_session(db, user)
    db.commit()

    response = RedirectResponse("/", status_code=303)
    response.set_cookie(value=token, **session_cookie_kwargs())
    return response


@router.post("/logout")
async def logout(request: Request, db: Session = Depends(get_db)) -> Response:
    await verified_form(request)
    token = request.cookies.get(settings.session_cookie, "")
    destroy_session(db, token)
    db.commit()

    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(settings.session_cookie, path="/")
    return response
