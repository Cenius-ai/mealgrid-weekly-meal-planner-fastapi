"""Test fixtures: an isolated SQLite file, a seeded app and signed-in clients."""

from __future__ import annotations

import itertools
import os
import shutil
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest

# The app reads DATABASE_URL at import time, so point it at a scratch file
# before anything from `app` is imported.
TEMP_DIR = Path(tempfile.mkdtemp(prefix="mealgrid-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEMP_DIR / 'test.db'}"
os.environ["SECRET_KEY"] = "cenius-test-8f2b41d67a90ce53"
os.environ["SECURE_COOKIES"] = "false"
os.environ.pop("PORT", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

from helpers import csrf_token, user_household_id  # noqa: E402

_signup_counter = itertools.count(1)
_week_counter = itertools.count()


@pytest.fixture(scope="session")
def client():
    """One app instance (lifespan runs the schema bootstrap + demo seed)."""
    with TestClient(app) as test_client:
        yield test_client
    shutil.rmtree(TEMP_DIR, ignore_errors=True)


@pytest.fixture
def anon(client):
    client.cookies.clear()
    return client


@pytest.fixture
def demo(anon):
    """The client signed in as the seeded demo account."""
    from helpers import login

    login(anon)
    return anon


@pytest.fixture
def second_client():
    """A separate cookie jar so two households can be exercised at once."""
    test_client = TestClient(app)
    yield test_client
    test_client.close()


class Household:
    """A freshly signed-up household with its own meals and empty week."""

    def __init__(self, client, email: str, password: str, display_name: str) -> None:
        self.client = client
        self.email = email
        self.password = password
        self.display_name = display_name

    @property
    def id(self) -> int:
        return user_household_id(self.email)


@pytest.fixture
def household(second_client):
    number = next(_signup_counter)
    email = f"cook{number:03d}@mealgrid.test"
    password = "gridlines9"
    display_name = f"Cook {number}"
    token = csrf_token(second_client, "/signup")
    response = second_client.post(
        "/signup",
        data={
            "csrf_token": token,
            "display_name": display_name,
            "email": email,
            "password": password,
        },
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text
    return Household(second_client, email, password, display_name)


@pytest.fixture
def next_week():
    """Unique Mondays in a far-future range so tests never collide."""

    def _next() -> date:
        return date(2031, 1, 6) + timedelta(weeks=next(_week_counter))

    return _next
