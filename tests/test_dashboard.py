"""The dashboard: this week at a glance, derived from the household's own data."""

from __future__ import annotations

import re
from datetime import date, timedelta

from sqlalchemy import select

from app.db import SessionLocal
from app.models import PlanEntry
from app.seed import DEMO_EMAIL
from app.services.week import SLOTS, current_monday

from helpers import post_meal, user_household_id

PLANNED_PATTERN = re.compile(r'<span>(\d+)</span><span class="stat-unit">of \d+ slots</span>')


def _planned_total(html: str) -> int:
    match = PLANNED_PATTERN.search(html)
    assert match is not None, "the planned-meals KPI is missing from the dashboard"
    return int(match.group(1))


def _first_empty_slot(household_id: int, monday: date) -> tuple[date, str] | None:
    with SessionLocal() as db:
        taken = {
            (entry.plan_date, entry.slot)
            for entry in db.execute(
                select(PlanEntry).where(
                    PlanEntry.household_id == household_id,
                    PlanEntry.plan_date >= monday,
                    PlanEntry.plan_date < monday + timedelta(days=7),
                )
            ).scalars().all()
        }
    for offset in range(7):
        day = monday + timedelta(days=offset)
        for slot in SLOTS:
            if (day, slot) not in taken:
                return day, slot
    return None


def test_dashboard_requires_a_session(anon):
    response = anon.get("/dashboard", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/login?next=")
    assert "dashboard" in response.headers["location"]


def test_dashboard_renders_seeded_metrics(demo):
    response = demo.get("/dashboard")
    assert response.status_code == 200
    body = response.text

    assert body.count('class="stat-label"') == 4
    for label in ("Planned meals", "Servings on the grid", "Shopping items", "Pantry staples"):
        assert label in body

    assert "of 21 slots" in body
    assert "Next up" in body
    assert "Ingredients by aisle" in body
    assert 'class="meter"' in body  # aisle breakdown bars
    assert "Meal library" in body
    # the seeded week is partly planned, so the panels are populated
    assert body.count('class="leader-row"') >= 6


def test_dashboard_counts_follow_the_current_week(demo):
    monday = current_monday()
    household = user_household_id(DEMO_EMAIL)
    before = _planned_total(demo.get("/dashboard").text)

    target = _first_empty_slot(household, monday)
    if target is None:  # a fully planned week: nothing to add, the KPI is maxed
        assert before == 21
        return

    response = post_meal(demo, household, target[0], target[1], "Beef Chilli", servings=4)
    assert response.status_code == 303

    after = _planned_total(demo.get("/dashboard").text)
    assert after == before + 1


def test_dashboard_renders_for_an_empty_household(household):
    response = household.client.get("/dashboard")
    assert response.status_code == 200
    body = response.text
    assert "Nothing planned this week" in body
    assert "No ingredients to buy" in body
    assert "No staples yet" in body
    assert "Meal library" in body
    assert "written for" in body  # the starter library still fills its panel


def test_dashboard_is_read_only_and_linked_to_the_detail_screens(demo):
    page = demo.get("/dashboard")
    body = page.text
    assert 'aria-current="page">Dashboard<' in body
    assert 'href="/?week=' in body
    assert 'href="/shopping-list?week=' in body
    assert 'href="/pantry"' in body
    assert 'rel="prev"' in body
    assert 'rel="next"' in body
    # the only POST on the dashboard is the sign-out control
    assert body.count('method="post"') == 1


def test_dashboard_is_reachable_from_every_screen(demo):
    for path in ("/", "/shopping-list", "/pantry"):
        body = demo.get(path).text
        assert 'href="/dashboard"' in body


def test_product_name_is_shown_across_the_app(anon, demo):
    assert "Mealgrid Weekly Meal Planner" in anon.get("/login").text
    assert "Mealgrid Weekly Meal Planner" in demo.get("/dashboard").text
    assert "Mealgrid Weekly Meal Planner" in demo.get("/").text
    assert "Mealgrid Weekly Meal Planner" in demo.get("/pantry").text
