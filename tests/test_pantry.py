"""Pantry staples: empty state, validation, case-insensitive dedupe, removal."""

from __future__ import annotations

from helpers import add_staple, csrf_token, staple_count, staple_id


def test_empty_pantry_invites_the_first_staple(household):
    page = household.client.get("/pantry")
    assert page.status_code == 200
    assert "No staples yet" in page.text
    assert 'id="staple-name"' in page.text
    assert 'action="/pantry"' in page.text


def test_blank_staple_name_is_rejected(household):
    token = csrf_token(household.client, "/pantry")
    response = household.client.post(
        "/pantry",
        data={"csrf_token": token, "name": "   "},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "Please enter a staple name" in response.text
    assert staple_count(household.id) == 0


def test_staple_is_added_and_listed(household):
    response = add_staple(household.client, "Flaky salt")
    assert response.status_code == 303
    assert response.headers["location"] == "/pantry"
    assert staple_count(household.id) == 1

    page = household.client.get("/pantry")
    assert 'class="leader-label">Flaky salt' in page.text


def test_duplicate_staple_folds_case_and_spacing(household):
    assert add_staple(household.client, "Olive Oil").status_code == 303

    token = csrf_token(household.client, "/pantry")
    response = household.client.post(
        "/pantry",
        data={"csrf_token": token, "name": "  olive   oil "},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "already in your pantry" in response.text
    assert staple_count(household.id) == 1

    page = household.client.get("/pantry")
    assert page.text.count('class="leader-label">') == 1


def test_removed_staple_stays_gone(household):
    add_staple(household.client, "Plain flour")
    staple = staple_id(household.id, "plain flour")
    assert staple is not None

    token = csrf_token(household.client, "/pantry")
    response = household.client.post(
        f"/pantry/{staple}/delete",
        data={"csrf_token": token},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert staple_count(household.id) == 0

    page = household.client.get("/pantry")
    assert "Plain flour" not in page.text
    assert "No staples yet" in page.text


def test_pantry_requires_a_session(anon):
    page = anon.get("/pantry", follow_redirects=False)
    assert page.status_code == 303
    assert "/login" in page.headers["location"]

    response = anon.post("/pantry", data={"name": "Salt"}, follow_redirects=False)
    assert response.status_code == 303
    assert "/login" in response.headers["location"]


def test_pantry_posts_require_the_csrf_token(household):
    household.client.get("/pantry")
    response = household.client.post(
        "/pantry",
        data={"name": "Sea salt"},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert staple_count(household.id) == 0
