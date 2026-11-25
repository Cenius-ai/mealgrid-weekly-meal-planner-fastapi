"""Shopping list: aisle grouping, servings scaling, pantry exclusion, scoping."""

from __future__ import annotations

import re
from datetime import timedelta

from helpers import add_staple, post_meal


def _plan_date(monday, offset: int):
    return monday + timedelta(days=offset)


def test_ingredients_are_grouped_by_aisle(household, next_week):
    monday = next_week()
    post_meal(household.client, household.id, monday, "dinner", "Salmon & Greens Traybake", 2)

    page = household.client.get(f"/shopping-list?week={monday.isoformat()}")
    assert page.status_code == 200
    body = page.text

    assert "Salmon fillets" in body
    assert "Produce" in body
    assert "Meat &amp; Seafood" in body or "Meat & Seafood" in body
    # the aisle heading carries a count pill
    assert 'class="count-pill"' in body


def test_quantities_sum_across_meals_in_the_same_aisle(household, next_week):
    monday = next_week()
    # Shakshuka (base 2) brings 400 g chopped tomatoes, Lentil Bolognese (base 4) 800 g.
    post_meal(household.client, household.id, _plan_date(monday, 0), "dinner", "Shakshuka", 2)
    post_meal(household.client, household.id, _plan_date(monday, 1), "dinner", "Lentil Bolognese", 4)

    page = household.client.get(f"/shopping-list?week={monday.isoformat()}")
    body = page.text
    assert body.count("Chopped tomatoes") == 1  # one aggregated line
    assert "1,200 g" in body


def test_servings_scale_the_quantities(household, next_week):
    monday = next_week()
    # Chicken & Orzo Traybake is written for 4; planned for 8 doubles every quantity.
    post_meal(household.client, household.id, monday, "dinner", "Chicken & Orzo Traybake", 8)

    page = household.client.get(f"/shopping-list?week={monday.isoformat()}")
    body = page.text
    assert "Orzo" in body
    assert "600 g" in body  # 300 g at base 4
    assert "1,600 g" in body  # chicken thighs 800 g at base 4


def test_pantry_staples_are_dropped_from_the_list(household, next_week):
    monday = next_week()
    response = add_staple(household.client, "Olive Oil")
    assert response.status_code == 303

    post_meal(household.client, household.id, monday, "dinner", "Shakshuka", 2)
    page = household.client.get(f"/shopping-list?week={monday.isoformat()}")
    body = page.text

    assert 'class="leader-label">Olive oil' not in body
    assert "pantry staple" in body  # the skipped-staples note
    assert "Chopped tomatoes" in body


def test_without_staples_every_ingredient_is_listed(household, next_week):
    monday = next_week()
    post_meal(household.client, household.id, monday, "dinner", "Shakshuka", 2)

    page = household.client.get(f"/shopping-list?week={monday.isoformat()}")
    assert 'class="leader-label">Olive oil' in page.text


def test_week_with_no_meals_has_an_empty_state(household):
    page = household.client.get("/shopping-list")
    assert page.status_code == 200
    assert "No meals planned for this week" in page.text
    assert 'href="/?week=' in page.text  # a link back to that week's plan


def test_list_is_scoped_to_the_selected_week(household, next_week):
    monday = next_week()
    other_week = next_week()
    post_meal(household.client, household.id, monday, "dinner", "Beef Chilli", 4)

    other = household.client.get(f"/shopping-list?week={other_week.isoformat()}")
    assert "No meals planned for this week" in other.text

    selected = household.client.get(f"/shopping-list?week={monday.isoformat()}")
    assert "Beef mince" in selected.text

    previous = household.client.get(f"/shopping-list?week={(monday - timedelta(days=7)).isoformat()}")
    assert "No meals planned for this week" in previous.text


def test_week_navigation_on_the_shopping_list_keeps_the_parameter(household, next_week):
    monday = next_week()
    post_meal(household.client, household.id, monday, "dinner", "Beef Chilli", 4)
    page = household.client.get(f"/shopping-list?week={monday.isoformat()}")

    assert f'href="/shopping-list?week={(monday + timedelta(days=7)).isoformat()}"' in page.text
    assert f'href="/shopping-list?week={(monday - timedelta(days=7)).isoformat()}"' in page.text


def test_invalid_week_on_the_list_falls_back(household):
    page = household.client.get("/shopping-list?week=tuesday-ish")
    assert page.status_code == 200
    assert "valid date" in page.text


def test_scaled_line_shows_the_driving_meals(household, next_week):
    monday = next_week()
    post_meal(household.client, household.id, _plan_date(monday, 0), "dinner", "Shakshuka", 2)
    post_meal(household.client, household.id, _plan_date(monday, 2), "lunch", "Shakshuka", 4)

    page = household.client.get(f"/shopping-list?week={monday.isoformat()}")
    match = re.search(
        r'<span class="leader-label">Chopped tomatoes</span>\s*<span class="leader-sub">(.*?)</span>',
        page.text,
        re.S,
    )
    assert match is not None
    assert match.group(1).count("Shakshuka") == 1  # listed once even when planned twice
    assert "1,200 g" in page.text  # 400 g + 800 g across the two planned servings
