"""Accounts: sign up, sign in, sign out and the demo credential."""

from __future__ import annotations

import re

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Household, Meal, User
from app.security import verify_password
from app.seed import DEMO_EMAIL, DEMO_PASSWORD

from helpers import csrf_token, post_form


def _user_row(email: str):
    with SessionLocal() as db:
        return db.execute(select(User).where(User.email == email)).scalars().first()


def _user_count(email: str) -> int:
    with SessionLocal() as db:
        return db.execute(
            select(func.count()).select_from(User).where(User.email == email)
        ).scalar_one()


def test_login_page_shows_the_demo_credential(anon):
    response = anon.get("/login")
    assert response.status_code == 200
    body = response.text
    assert "Demo: cenius@cenius.ai / cenius" in body
    assert 'name="csrf_token"' in body
    assert 'href="/signup"' in body
    assert 'type="password"' in body


def test_signed_out_visitor_is_sent_to_login(anon):
    response = anon.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/login?next=")

    shopping = anon.get("/shopping-list", follow_redirects=False)
    assert shopping.status_code == 303
    assert shopping.headers["location"].startswith("/login")

    pantry = anon.get("/pantry", follow_redirects=False)
    assert pantry.status_code == 303
    assert "/login" in pantry.headers["location"]


def test_demo_login_reaches_the_weekly_plan(anon):
    response = post_form(
        anon,
        "/login",
        {"email": DEMO_EMAIL, "password": DEMO_PASSWORD, "next": "/"},
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/"

    set_cookie = response.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    page = anon.get("/")
    assert page.status_code == 200
    assert "Weekly plan" in page.text
    assert "Cenius Demo" in page.text  # identity in the header


def test_demo_login_accepts_the_second_seeded_account(anon):
    response = post_form(
        anon,
        "/login",
        {"email": "demo@mealgrid.local", "password": DEMO_PASSWORD},
    )
    assert response.status_code == 303
    assert anon.get("/").status_code == 200


def test_wrong_password_shows_one_non_enumerating_message(anon):
    response = post_form(anon, "/login", {"email": DEMO_EMAIL, "password": "***REDACTED-SECRET***"})
    assert response.status_code in (200, 400)
    assert response.text.count("Email or password is incorrect") == 1


def test_unknown_email_shows_the_same_message(anon):
    response = post_form(anon, "/login", {"email": "nobody@mealgrid.test", "password": "whatever9"})
    assert "Email or password is incorrect" in response.text


def test_login_requires_the_csrf_token(anon):
    anon.get("/login")
    response = anon.post(
        "/login",
        data={"email": DEMO_EMAIL, "password": DEMO_PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "That form expired" in response.text


def test_signup_rejects_a_blank_display_name(anon):
    token = csrf_token(anon, "/signup")
    response = anon.post(
        "/signup",
        data={"csrf_token": token, "display_name": "   ", "email": "blank@mealgrid.test", "password": "gridlines9"},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "Please enter your name" in response.text
    assert _user_count("blank@mealgrid.test") == 0


def test_signup_rejects_a_malformed_email(anon):
    token = csrf_token(anon, "/signup")
    response = anon.post(
        "/signup",
        data={"csrf_token": token, "display_name": "Sam Cook", "email": "not-an-email", "password": "gridlines9"},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "Please enter a valid email address" in response.text
    assert _user_count("not-an-email") == 0


def test_signup_rejects_a_duplicate_email(anon):
    token = csrf_token(anon, "/signup")
    response = anon.post(
        "/signup",
        data={"csrf_token": token, "display_name": "Copy Cat", "email": DEMO_EMAIL, "password": "gridlines9"},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "That email is already registered" in response.text
    with SessionLocal() as db:
        total = db.execute(
            select(func.count()).select_from(User).where(func.lower(User.email) == DEMO_EMAIL)
        ).scalar_one()
    assert total == 1


def test_signup_rejects_a_short_password(anon):
    token = csrf_token(anon, "/signup")
    response = anon.post(
        "/signup",
        data={"csrf_token": token, "display_name": "Short Pass", "email": "short@mealgrid.test", "password": "abc12"},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "Password must be at least 8 characters" in response.text
    assert _user_count("short@mealgrid.test") == 0


def test_signup_creates_a_hashed_account_and_starter_library(anon):
    token = csrf_token(anon, "/signup")
    response = anon.post(
        "/signup",
        data={
            "csrf_token": token,
            "display_name": "Nora Fields",
            "email": "nora@mealgrid.test",
            "password": "harvest2026",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/"

    user = _user_row("nora@mealgrid.test")
    assert user is not None
    assert user.display_name == "Nora Fields"
    assert user.password_hash.startswith("pbkdf2_sha256$")
    assert "harvest2026" not in user.password_hash
    assert verify_password("harvest2026", user.password_hash)

    with SessionLocal() as db:
        household = db.get(Household, user.household_id)
        meals = db.execute(
            select(func.count()).select_from(Meal).where(Meal.household_id == user.household_id)
        ).scalar_one()
    assert household is not None
    assert meals >= 10  # the starter library makes the first visit usable

    page = anon.get("/")
    assert page.status_code == 200
    assert "Nora Fields" in page.text
    assert "Nothing planned yet" in page.text  # a new week starts empty


def test_session_survives_navigation_between_screens(demo):
    plan = demo.get("/")
    shopping = demo.get("/shopping-list")
    pantry = demo.get("/pantry")
    for response in (plan, shopping, pantry):
        assert response.status_code == 200
        assert "Sign out" in response.text
    assert re.search(r'aria-current="page">Plan<', plan.text)
    assert re.search(r'aria-current="page">Pantry<', pantry.text)


def test_logout_invalidates_the_session(demo):
    token = csrf_token(demo, "/")
    response = demo.post("/logout", data={"csrf_token": token}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"

    after = demo.get("/", follow_redirects=False)
    assert after.status_code == 303
    assert "/login" in after.headers["location"]


def test_demo_password_is_stored_as_a_salted_hash(demo):
    user = _user_row(DEMO_EMAIL)
    assert user is not None
    assert user.password_hash != DEMO_PASSWORD
    assert user.password_hash.startswith("pbkdf2_sha256$")
    assert verify_password(DEMO_PASSWORD, user.password_hash)
    assert not verify_password("wrong-password", user.password_hash)
