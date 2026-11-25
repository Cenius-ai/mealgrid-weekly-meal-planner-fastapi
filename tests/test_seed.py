"""The demo seed: complete enough to fill every screen, and idempotent."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Household, Meal, MealIngredient, PantryStaple, PlanEntry, User
from app.seed import DEMO_EMAIL, DEMO_PASSWORD, DEMO_PLAN, MEAL_LIBRARY, STAPLE_NAMES, seed_demo
from app.security import verify_password
from app.services.week import current_monday


def _counts(db) -> dict[str, int]:
    return {
        "households": db.execute(select(func.count()).select_from(Household)).scalar_one(),
        "users": db.execute(select(func.count()).select_from(User)).scalar_one(),
        "meals": db.execute(select(func.count()).select_from(Meal)).scalar_one(),
        "ingredients": db.execute(select(func.count()).select_from(MealIngredient)).scalar_one(),
        "plan_entries": db.execute(select(func.count()).select_from(PlanEntry)).scalar_one(),
        "staples": db.execute(select(func.count()).select_from(PantryStaple)).scalar_one(),
    }


def test_seed_is_idempotent():
    with SessionLocal() as db:
        seed_demo(db)
        before = _counts(db)
        seed_demo(db)
        seed_demo(db)
        after = _counts(db)
    assert before == after


def test_demo_household_is_populated():
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == DEMO_EMAIL)).scalars().first()
        assert user is not None
        assert user.display_name
        assert verify_password(DEMO_PASSWORD, user.password_hash)

        meals = db.execute(
            select(Meal).where(Meal.household_id == user.household_id)
        ).scalars().all()
        assert len(meals) >= len(MEAL_LIBRARY)

        aisles = {
            ingredient.aisle
            for ingredient in db.execute(
                select(MealIngredient).join(Meal).where(Meal.household_id == user.household_id)
            ).scalars().all()
        }
        assert {"Produce", "Pantry", "Dairy & Eggs", "Meat & Seafood"}.issubset(aisles)

        staples = db.execute(
            select(PantryStaple).where(PantryStaple.household_id == user.household_id)
        ).scalars().all()
        assert {staple.name for staple in staples} == set(STAPLE_NAMES)

        seeded_week = db.execute(
            select(PlanEntry).where(
                PlanEntry.household_id == user.household_id,
                PlanEntry.plan_date >= current_monday(),
                PlanEntry.plan_date < current_monday() + timedelta(days=7),
            )
        ).scalars().all()
        assert len(seeded_week) >= len(DEMO_PLAN)
        assert len({entry.slot for entry in seeded_week}) == 3


def test_seed_plan_leaves_some_cells_empty():
    """The demo week is deliberately partial so empty cells and empty states show."""
    assert len(DEMO_PLAN) < 21
    assert len({(offset, slot) for offset, slot, _meal, _servings in DEMO_PLAN}) == len(DEMO_PLAN)


def test_every_seeded_meal_has_ingredients():
    with SessionLocal() as db:
        rows = db.execute(
            select(Meal.household_id, Meal.id, func.count(MealIngredient.id))
            .outerjoin(MealIngredient, MealIngredient.meal_id == Meal.id)
            .group_by(Meal.id)
        ).all()
    assert rows
    empty = [meal_id for _household, meal_id, count in rows if count == 0]
    assert empty == []
