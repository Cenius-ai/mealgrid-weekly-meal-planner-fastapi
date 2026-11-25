"""Idempotent demo seed.

A first boot produces a household that already looks lived-in: a meal library
with ingredients spread across aisles, a partly planned current week, three
pantry staples and two working sign-ins (the standard Cenius demo account plus
the demo@mealgrid.local account from the plan). Every insert is
check-before-insert keyed on a natural key, so restarts never duplicate rows.

The seed runs on the normal boot path (see app.main.lifespan) and can also be
invoked on its own as a module (python3 -m seed) — it exits and never starts the
HTTP server.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import SessionLocal, init_db
from .models import (
    Household,
    Meal,
    MealIngredient,
    PantryStaple,
    PlanEntry,
    User,
    UserSession,
    utcnow,
)
from .security import hash_password
from .services.shopping import normalize_name
from .services.week import current_monday

# --- demo identity -------------------------------------------------------
DEMO_EMAIL = "cenius@cenius.ai"
DEMO_USERNAME = "cenius"
DEMO_PASSWORD = "cenius"
DEMO_DISPLAY_NAME = "Cenius Demo"

# The plan's own demo identity — seeded into the same household so both
# documented logins land on the same rich demo data.
PLAN_DEMO_EMAIL = "demo@mealgrid.local"
PLAN_DEMO_DISPLAY_NAME = "Dana Rivera"

HOUSEHOLD_NAME = "The Demo Household"

STAPLE_NAMES: tuple[str, ...] = ("Olive oil", "Salt", "Black pepper")

# --- meal library --------------------------------------------------------
# (name, quantity, unit, aisle)
MEAL_LIBRARY: tuple[dict, ...] = (
    {
        "name": "Overnight Oats with Berries",
        "base_servings": 2,
        "ingredients": (
            ("Rolled oats", 100, "g", "Pantry"),
            ("Oat milk", 250, "ml", "Dairy & Eggs"),
            ("Blueberries", 125, "g", "Produce"),
            ("Maple syrup", 1, "tbsp", "Pantry"),
            ("Chia seeds", 1, "tbsp", "Pantry"),
        ),
    },
    {
        "name": "Shakshuka",
        "base_servings": 2,
        "ingredients": (
            ("Eggs", 4, "", "Dairy & Eggs"),
            ("Chopped tomatoes", 400, "g", "Pantry"),
            ("Red pepper", 1, "", "Produce"),
            ("Onion", 1, "", "Produce"),
            ("Olive oil", 2, "tbsp", "Pantry"),
            ("Smoked paprika", 1, "tsp", "Pantry"),
            ("Salt", 0.5, "tsp", "Pantry"),
            ("Sourdough loaf", 1, "loaf", "Bakery"),
        ),
    },
    {
        "name": "Chicken & Orzo Traybake",
        "base_servings": 4,
        "ingredients": (
            ("Chicken thighs", 800, "g", "Meat & Seafood"),
            ("Orzo", 300, "g", "Pantry"),
            ("Lemon", 1, "", "Produce"),
            ("Garlic cloves", 4, "clove", "Produce"),
            ("Olive oil", 3, "tbsp", "Pantry"),
            ("Feta", 100, "g", "Dairy & Eggs"),
            ("Baby spinach", 120, "g", "Produce"),
        ),
    },
    {
        "name": "Lentil Bolognese",
        "base_servings": 4,
        "ingredients": (
            ("Red lentils", 250, "g", "Pantry"),
            ("Chopped tomatoes", 800, "g", "Pantry"),
            ("Carrot", 2, "", "Produce"),
            ("Celery sticks", 2, "stick", "Produce"),
            ("Onion", 1, "", "Produce"),
            ("Olive oil", 2, "tbsp", "Pantry"),
            ("Spaghetti", 400, "g", "Pantry"),
        ),
    },
    {
        "name": "Salmon & Greens Traybake",
        "base_servings": 2,
        "ingredients": (
            ("Salmon fillets", 2, "fillet", "Meat & Seafood"),
            ("Tenderstem broccoli", 200, "g", "Produce"),
            ("New potatoes", 500, "g", "Produce"),
            ("Olive oil", 2, "tbsp", "Pantry"),
            ("Lemon", 1, "", "Produce"),
        ),
    },
    {
        "name": "Halloumi & Chickpea Salad",
        "base_servings": 2,
        "ingredients": (
            ("Halloumi", 200, "g", "Dairy & Eggs"),
            ("Chickpeas", 400, "g", "Pantry"),
            ("Cucumber", 1, "", "Produce"),
            ("Cherry tomatoes", 200, "g", "Produce"),
            ("Red onion", 1, "", "Produce"),
            ("Olive oil", 2, "tbsp", "Pantry"),
            ("Lemon", 1, "", "Produce"),
        ),
    },
    {
        "name": "Saturday Pancakes",
        "base_servings": 4,
        "ingredients": (
            ("Plain flour", 250, "g", "Pantry"),
            ("Eggs", 2, "", "Dairy & Eggs"),
            ("Milk", 300, "ml", "Dairy & Eggs"),
            ("Butter", 50, "g", "Dairy & Eggs"),
            ("Maple syrup", 4, "tbsp", "Pantry"),
            ("Blueberries", 150, "g", "Produce"),
        ),
    },
    {
        "name": "Beef Chilli",
        "base_servings": 4,
        "ingredients": (
            ("Beef mince", 500, "g", "Meat & Seafood"),
            ("Kidney beans", 400, "g", "Pantry"),
            ("Chopped tomatoes", 400, "g", "Pantry"),
            ("Onion", 1, "", "Produce"),
            ("Ground cumin", 2, "tsp", "Pantry"),
            ("Black pepper", 0.5, "tsp", "Pantry"),
            ("Olive oil", 1, "tbsp", "Pantry"),
            ("Basmati rice", 300, "g", "Pantry"),
        ),
    },
    {
        "name": "Pea & Mint Soup",
        "base_servings": 4,
        "ingredients": (
            ("Frozen peas", 600, "g", "Frozen"),
            ("Onion", 1, "", "Produce"),
            ("Vegetable stock cubes", 2, "cube", "Pantry"),
            ("Olive oil", 1, "tbsp", "Pantry"),
            ("Fresh mint", 10, "g", "Produce"),
            ("Sourdough loaf", 1, "loaf", "Bakery"),
        ),
    },
    {
        "name": "Mushroom Omelette",
        "base_servings": 2,
        "ingredients": (
            ("Eggs", 3, "", "Dairy & Eggs"),
            ("Chestnut mushrooms", 150, "g", "Produce"),
            ("Butter", 20, "g", "Dairy & Eggs"),
            ("Chives", 10, "g", "Produce"),
            ("Sourdough loaf", 1, "loaf", "Bakery"),
        ),
    },
)

# (day_offset_from_monday, slot, meal name, servings)
DEMO_PLAN: tuple[tuple[int, str, str, int], ...] = (
    (0, "breakfast", "Overnight Oats with Berries", 2),
    (0, "lunch", "Halloumi & Chickpea Salad", 2),
    (0, "dinner", "Chicken & Orzo Traybake", 4),
    (1, "breakfast", "Shakshuka", 2),
    (1, "dinner", "Lentil Bolognese", 6),
    (2, "breakfast", "Overnight Oats with Berries", 2),
    (2, "lunch", "Pea & Mint Soup", 4),
    (2, "dinner", "Salmon & Greens Traybake", 2),
    (3, "dinner", "Beef Chilli", 4),
    (4, "dinner", "Mushroom Omelette", 2),
    (5, "breakfast", "Saturday Pancakes", 6),
    (5, "dinner", "Halloumi & Chickpea Salad", 3),
    (6, "lunch", "Pea & Mint Soup", 2),
    (6, "dinner", "Lentil Bolognese", 4),
)


def seed_meal_library(db: Session, household_id: int) -> dict[str, Meal]:
    """Insert the starter meal library for a household, skipping existing names."""
    existing = {
        meal.name: meal
        for meal in db.execute(select(Meal).where(Meal.household_id == household_id)).scalars().all()
    }
    for spec in MEAL_LIBRARY:
        if spec["name"] in existing:
            continue
        meal = Meal(
            household_id=household_id,
            name=spec["name"],
            base_servings=spec["base_servings"],
        )
        db.add(meal)
        db.flush()  # meal.id is needed for its ingredient rows
        for position, (name, quantity, unit, aisle) in enumerate(spec["ingredients"]):
            db.add(
                MealIngredient(
                    meal_id=meal.id,
                    name=name,
                    quantity=float(quantity),
                    unit=unit,
                    aisle=aisle,
                    position=position,
                )
            )
        existing[meal.name] = meal
    db.flush()
    return existing


def _get_or_create_staple(db: Session, household_id: int, name: str) -> bool:
    normalized = normalize_name(name)
    found = db.execute(
        select(PantryStaple).where(
            PantryStaple.household_id == household_id,
            PantryStaple.normalized_name == normalized,
        )
    ).scalars().first()
    if found is not None:
        return False
    db.add(PantryStaple(household_id=household_id, name=name.strip(), normalized_name=normalized))
    db.flush()
    return True


def _get_or_create_user(db: Session, email: str, display_name: str, household_id: int) -> tuple[User, bool]:
    user = db.execute(select(User).where(User.email == email)).scalars().first()
    if user is not None:
        if user.household_id != household_id:
            user.household_id = household_id
        return user, False
    user = User(
        email=email,
        display_name=display_name,
        password_hash=hash_password(DEMO_PASSWORD),
        household_id=household_id,
    )
    db.add(user)
    db.flush()
    return user, True


def purge_expired_sessions(db: Session, now: Optional[datetime] = None) -> int:
    cutoff = now or utcnow()
    result = db.execute(delete(UserSession).where(UserSession.expires_at <= cutoff))
    return int(result.rowcount or 0)


def seed_demo(db: Session) -> dict[str, int]:
    """Create anything the demo household is missing. Safe to run repeatedly."""
    created = {"households": 0, "users": 0, "meals": 0, "staples": 0, "plan_entries": 0}

    household = db.execute(
        select(Household).where(Household.name == HOUSEHOLD_NAME)
    ).scalars().first()
    if household is None:
        household = Household(name=HOUSEHOLD_NAME)
        db.add(household)
        db.flush()
        created["households"] += 1

    _, demo_created = _get_or_create_user(db, DEMO_EMAIL, DEMO_DISPLAY_NAME, household.id)
    _, plan_created = _get_or_create_user(db, PLAN_DEMO_EMAIL, PLAN_DEMO_DISPLAY_NAME, household.id)
    created["users"] += int(demo_created) + int(plan_created)

    meals_before = db.execute(
        select(Meal.id).where(Meal.household_id == household.id)
    ).scalars().all()
    meals = seed_meal_library(db, household.id)
    created["meals"] += len(meals) - len(meals_before)

    for staple_name in STAPLE_NAMES:
        if _get_or_create_staple(db, household.id, staple_name):
            created["staples"] += 1

    monday = current_monday()
    for offset, slot, meal_name, servings in DEMO_PLAN:
        plan_date = monday + timedelta(days=offset)
        meal = meals.get(meal_name)
        if meal is None:
            continue
        existing = db.execute(
            select(PlanEntry.id).where(
                PlanEntry.household_id == household.id,
                PlanEntry.plan_date == plan_date,
                PlanEntry.slot == slot,
            )
        ).scalars().first()
        if existing is not None:
            continue
        db.add(
            PlanEntry(
                household_id=household.id,
                meal_id=meal.id,
                plan_date=plan_date,
                slot=slot,
                servings=servings,
            )
        )
        created["plan_entries"] += 1

    purge_expired_sessions(db)
    db.commit()
    return created


def seed_new_household(db: Session, household_id: int) -> None:
    """Give a brand-new sign-up the same starter library so it is usable at once."""
    seed_meal_library(db, household_id)


def seed_database() -> dict[str, int]:
    """Entry point for the standalone seed command: schema + demo data, then exit.

    Never prints or logs a credential: the demo password is documented on the
    sign-in card and in the README, not in stdout.
    """
    init_db()
    with SessionLocal() as db:
        created = seed_demo(db)
    summary = ", ".join(f"{key}={value}" for key, value in created.items())
    print(f"Mealgrid seed complete: {summary}")
    return created


if __name__ == "__main__":
    seed_database()
