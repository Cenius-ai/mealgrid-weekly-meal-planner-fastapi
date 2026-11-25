"""Security floor: headers, CSRF, session scoping and cross-household access."""

from __future__ import annotations

from app.db import SessionLocal
from app.models import PantryStaple
from app.seed import DEMO_EMAIL

from helpers import add_staple, csrf_token, plan_entry_id, plan_entry_servings, post_meal, user_household_id


def test_security_headers_are_set_on_every_page(anon):
    response = anon.get("/login")
    headers = response.headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "strict-origin-when-cross-origin"
    policy = headers["content-security-policy"]
    assert "script-src 'self'" in policy
    assert "default-src 'self'" in policy
    assert "frame-ancestors 'none'" in policy


def test_pages_carry_no_inline_scripts_or_handlers(demo):
    for path in ("/", "/shopping-list", "/pantry"):
        body = demo.get(path).text
        assert "<script>" not in body
        assert "onclick=" not in body
        assert "style=" not in body
        assert 'src="/static/js/app.js"' in body


def test_css_and_js_are_served_locally(anon):
    css = anon.get("/static/css/app.css")
    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    js = anon.get("/static/js/app.js")
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
    font = anon.get("/static/fonts/inter-latin-var.woff2")
    assert font.status_code == 200


def test_cross_household_plan_entry_is_not_found(demo, household, next_week):
    monday = next_week()
    demo_household = user_household_id(DEMO_EMAIL)
    post_meal(demo, demo_household, monday, "dinner", "Beef Chilli", 4)
    entry_id = plan_entry_id(demo_household, monday, "dinner")
    assert entry_id is not None

    token = csrf_token(household.client, f"/?week={monday.isoformat()}")
    response = household.client.post(
        f"/plan/{entry_id}/servings",
        data={"csrf_token": token, "servings": "12"},
        follow_redirects=False,
    )
    assert response.status_code == 404
    assert plan_entry_servings(entry_id) == 4

    delete = household.client.post(
        f"/plan/{entry_id}/delete",
        data={"csrf_token": token},
        follow_redirects=False,
    )
    assert delete.status_code == 404
    assert plan_entry_id(demo_household, monday, "dinner") == entry_id


def test_cross_household_staple_is_not_found(household, next_week):
    other_household_id = household.id
    add_staple(household.client, "Smoked paprika")

    from helpers import staple_id

    staple = staple_id(other_household_id, "smoked paprika")
    assert staple is not None

    # A second, unrelated household tries to delete it.
    from fastapi.testclient import TestClient

    from app.main import app

    intruder = TestClient(app)
    try:
        token = csrf_token(intruder, "/signup")
        signup = intruder.post(
            "/signup",
            data={
                "csrf_token": token,
                "display_name": "Intruder",
                "email": "intruder@mealgrid.test",
                "password": "gridlines9",
            },
            follow_redirects=False,
        )
        assert signup.status_code == 303
        intruder_token = csrf_token(intruder, "/pantry")
        response = intruder.post(
            f"/pantry/{staple}/delete",
            data={"csrf_token": intruder_token},
            follow_redirects=False,
        )
        assert response.status_code == 404
        with SessionLocal() as db:
            assert db.get(PantryStaple, staple) is not None
    finally:
        intruder.close()


def test_unknown_page_renders_the_app_shell(demo):
    response = demo.get("/no-such-page")
    assert response.status_code == 404
    assert "Page not found" in response.text
    assert "Mealgrid" in response.text
    assert "Sign out" in response.text  # still inside the signed-in shell


def test_health_endpoint(anon):
    response = anon.get("/health")
    assert response.status_code == 200
    assert response.text == "ok"


def test_login_redirect_preserves_the_requested_page(anon):
    response = anon.get("/shopping-list", follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/login?next=")
    assert "shopping-list" in location

    from helpers import post_form

    follow = post_form(anon, "/login", {"email": DEMO_EMAIL, "password": "cenius", "next": "/shopping-list"})
    assert follow.status_code == 303
    assert follow.headers["location"] == "/shopping-list"


def test_open_redirect_is_refused(anon):
    from helpers import post_form

    response = post_form(anon, "/login", {"email": DEMO_EMAIL, "password": "cenius", "next": "https://evil.example"})
    assert response.status_code == 303
    assert response.headers["location"] == "/"
