"""Shared helpers for the Mealgrid test suite."""

from __future__ import annotations

import re
from datetime import date
from typing import Optional

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Meal, PantryStaple, PlanEntry, User
from app.seed import DEMO_EMAIL, DEMO_PASSWORD
from app.services.shopping import normalize_name
from app.services.week import monday_of

CSRF_PATTERN = re.compile(r'name="csrf_token" value="([^"]+)"')


def csrf_token(client, path: str = "/login") -> str:
    """Fetch a page and pull its CSRF token (the cookie is set on the same GET)."""
    response = client.get(path)
    match = CSRF_PATTERN.search(response.text)
    assert match is not None, f"no CSRF token rendered on {path} (status {response.status_code})"
    return match.group(1)


def post_form(client, path: str, data: dict, token_path: str = "/login"):
    payload = {"csrf_token": csrf_token(client, token_path)}
    payload.update(data)
    return client.post(path, data=payload, follow_redirects=False)


def login(client, email: str = DEMO_EMAIL, password: str = DEMO_PASSWORD):
    response = post_form(client, "/login", {"email": email, "password": password, "next": "/"})
    assert response.status_code == 303, response.text
    return response


def user_household_id(email: str) -> int:
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == email)).scalars().first()
    assert user is not None, f"no user row for {email}"
    return user.household_id


def meal_id(household_id: int, name: str) -> int:
    with SessionLocal() as db:
        meal = db.execute(
            select(Meal).where(Meal.household_id == household_id, Meal.name == name)
        ).scalars().first()
    assert meal is not None, f"{name!r} is not in the household meal library"
    return meal.id


def plan_entry_id(household_id: int, plan_date: date, slot: str) -> Optional[int]:
    with SessionLocal() as db:
        entry = db.execute(
            select(PlanEntry).where(
                PlanEntry.household_id == household_id,
                PlanEntry.plan_date == plan_date,
                PlanEntry.slot == slot,
            )
        ).scalars().first()
    return entry.id if entry is not None else None


def plan_entry_servings(entry_id: int) -> int:
    with SessionLocal() as db:
        entry = db.get(PlanEntry, entry_id)
        assert entry is not None, f"plan entry {entry_id} disappeared"
        return entry.servings


def count_plan_entries(household_id: int, monday: date) -> int:
    from datetime import timedelta

    with SessionLocal() as db:
        return db.execute(
            select(func.count())
            .select_from(PlanEntry)
            .where(
                PlanEntry.household_id == household_id,
                PlanEntry.plan_date >= monday,
                PlanEntry.plan_date < monday + timedelta(days=7),
            )
        ).scalar_one()


def post_meal(client, household_id: int, plan_date: date, slot: str, meal_name: str, servings: Optional[int] = None):
    token = csrf_token(client, f"/?week={monday_of(plan_date).isoformat()}")
    payload = {
        "csrf_token": token,
        "plan_date": plan_date.isoformat(),
        "slot": slot,
        "meal_id": meal_id(household_id, meal_name),
    }
    if servings is not None:
        payload["servings"] = str(servings)
    return client.post("/plan", data=payload, follow_redirects=False)


def add_staple(client, name: str):
    token = csrf_token(client, "/pantry")
    return client.post("/pantry", data={"csrf_token": token, "name": name}, follow_redirects=False)


def staple_count(household_id: int) -> int:
    with SessionLocal() as db:
        return db.execute(
            select(func.count())
            .select_from(PantryStaple)
            .where(PantryStaple.household_id == household_id)
        ).scalar_one()


def staple_id(household_id: int, name: str) -> Optional[int]:
    with SessionLocal() as db:
        staple = db.execute(
            select(PantryStaple).where(
                PantryStaple.household_id == household_id,
                PantryStaple.normalized_name == normalize_name(name),
            )
        ).scalars().first()
    return staple.id if staple is not None else None
