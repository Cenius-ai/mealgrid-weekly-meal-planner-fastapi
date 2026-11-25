"""The weekly grid: rendering, week navigation, add / rescale / remove."""

from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy import select

from app.db import SessionLocal
from app.models import PlanEntry
from app.seed import DEMO_EMAIL

from helpers import (
    count_plan_entries,
    csrf_token,
    plan_entry_id,
    plan_entry_servings,
    post_meal,
    user_household_id,
)

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def test_grid_renders_seven_days_and_three_slots(demo):
    response = demo.get("/")
    assert response.status_code == 200
    body = response.text

    assert body.count('class="day-head') == 7
    assert body.count('class="slot-head"') == 3
    for short in WEEKDAYS:
        assert f'<span class="day-name">{short}</span>' in body
    for slot in ("Breakfast", "Lunch", "Dinner"):
        assert f'class="slot-head">{slot}</th>' in body
    # each of the 21 cells holds a form (add or servings/remove)
    assert body.count('<td class="cell') == 21


def test_week_navigation_keeps_the_week_parameter(demo, next_week):
    monday = next_week()
    page = demo.get(f"/?week={monday.isoformat()}")
    assert page.status_code == 200

    previous = (monday - timedelta(days=7)).isoformat()
    following = (monday + timedelta(days=7)).isoformat()
    assert f'href="/?week={previous}"' in page.text
    assert f'href="/?week={following}"' in page.text
    # the grid shows that week's seven days
    from app.services.week import MONTH_SHORT

    for offset in range(7):
        day = monday + timedelta(days=offset)
        assert f'<span class="day-date">{day.day} {MONTH_SHORT[day.month - 1]}</span>' in page.text


def test_invalid_week_falls_back_with_a_notice(demo):
    page = demo.get("/?week=not-a-date")
    assert page.status_code == 200
    assert "valid date" in page.text
    out_of_range = demo.get("/?week=1899-01-01")
    assert out_of_range.status_code == 200
    assert "valid date" in out_of_range.text


def test_added_meal_persists_across_reload(demo, next_week):
    monday = next_week()
    household = user_household_id(DEMO_EMAIL)

    response = post_meal(demo, household, monday, "dinner", "Beef Chilli", servings=4)
    assert response.status_code == 303
    assert response.headers["location"] == f"/?week={monday.isoformat()}"

    page = demo.get(f"/?week={monday.isoformat()}")
    assert '<p class="meal-name">Beef Chilli</p>' in page.text

    entry_id = plan_entry_id(household, monday, "dinner")
    assert entry_id is not None

    reloaded = demo.get(f"/?week={monday.isoformat()}")
    assert '<p class="meal-name">Beef Chilli</p>' in reloaded.text
    assert count_plan_entries(household, monday) == 1


def test_servings_update_persists_and_rescales(demo, next_week):
    monday = next_week()
    household = user_household_id(DEMO_EMAIL)

    post_meal(demo, household, monday, "lunch", "Shakshuka", servings=2)
    entry_id = plan_entry_id(household, monday, "lunch")
    assert entry_id is not None

    token = csrf_token(demo, f"/?week={monday.isoformat()}")
    response = demo.post(
        f"/plan/{entry_id}/servings",
        data={"csrf_token": token, "servings": "6"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert plan_entry_servings(entry_id) == 6

    page = demo.get(f"/?week={monday.isoformat()}")
    match = re.search(rf'id="servings-{entry_id}".*?value="(\d+)"', page.text, re.S)
    assert match is not None and match.group(1) == "6"
    assert "\u00d73" in page.text  # 6 servings against a 2-serving recipe


def test_out_of_range_servings_is_refused(demo, next_week):
    monday = next_week()
    household = user_household_id(DEMO_EMAIL)
    post_meal(demo, household, monday, "lunch", "Shakshuka", servings=2)
    entry_id = plan_entry_id(household, monday, "lunch")

    token = csrf_token(demo, f"/?week={monday.isoformat()}")
    response = demo.post(
        f"/plan/{entry_id}/servings",
        data={"csrf_token": token, "servings": "99"},
        follow_redirects=True,
    )
    assert plan_entry_servings(entry_id) == 2
    assert "Servings must be a whole number between 1 and 24" in response.text


def test_removing_a_meal_empties_the_cell(demo, next_week):
    monday = next_week()
    household = user_household_id(DEMO_EMAIL)
    post_meal(demo, household, monday, "breakfast", "Saturday Pancakes", servings=4)
    entry_id = plan_entry_id(household, monday, "breakfast")
    assert entry_id is not None

    token = csrf_token(demo, f"/?week={monday.isoformat()}")
    response = demo.post(f"/plan/{entry_id}/delete", data={"csrf_token": token}, follow_redirects=False)
    assert response.status_code == 303

    with SessionLocal() as db:
        assert db.get(PlanEntry, entry_id) is None
    page = demo.get(f"/?week={monday.isoformat()}")
    assert '<p class="meal-name">Saturday Pancakes</p>' not in page.text
    assert count_plan_entries(household, monday) == 0


def test_adding_twice_to_one_slot_replaces_the_meal(demo, next_week):
    monday = next_week()
    household = user_household_id(DEMO_EMAIL)

    post_meal(demo, household, monday, "dinner", "Beef Chilli", servings=4)
    post_meal(demo, household, monday, "dinner", "Lentil Bolognese", servings=2)

    with SessionLocal() as db:
        entries = db.execute(
            select(PlanEntry).where(
                PlanEntry.household_id == household,
                PlanEntry.plan_date == monday,
                PlanEntry.slot == "dinner",
            )
        ).scalars().all()
    assert len(entries) == 1
    with SessionLocal() as db:
        meal_name = db.get(PlanEntry, entries[0].id).meal.name
    assert meal_name == "Lentil Bolognese"


def test_planned_meals_stay_when_navigating_weeks(demo, next_week):
    monday = next_week()
    household = user_household_id(DEMO_EMAIL)
    post_meal(demo, household, monday, "dinner", "Beef Chilli", servings=5)

    demo.get(f"/?week={(monday + timedelta(days=7)).isoformat()}")
    demo.get(f"/?week={(monday - timedelta(days=7)).isoformat()}")
    page = demo.get(f"/?week={monday.isoformat()}")
    assert '<p class="meal-name">Beef Chilli</p>' in page.text
    entry_id = plan_entry_id(household, monday, "dinner")
    assert plan_entry_servings(entry_id) == 5


def test_empty_week_invites_the_first_meal(household):
    page = household.client.get("/")
    assert page.status_code == 200
    assert "Nothing planned yet" in page.text
    assert page.text.count('class="cell-add"') == 21


def test_plan_mutations_require_a_session(anon):
    response = anon.post(
        "/plan",
        data={"plan_date": "2031-01-06", "slot": "dinner", "meal_id": "1", "servings": "4"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "/login" in response.headers["location"]


def test_plan_mutations_require_the_csrf_token(demo, next_week):
    monday = next_week()
    household = user_household_id(DEMO_EMAIL)
    demo.get(f"/?week={monday.isoformat()}")
    response = demo.post(
        "/plan",
        data={
            "plan_date": monday.isoformat(),
            "slot": "dinner",
            "meal_id": "1",
            "servings": "4",
        },
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert count_plan_entries(household, monday) == 0
