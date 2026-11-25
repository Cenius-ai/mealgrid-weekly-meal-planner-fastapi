"""Shopping-list aggregation.

Quantities are derived at render time as
`ingredient.quantity × (planned servings ÷ meal base servings)`, summed per
normalized ingredient name + unit, grouped by supermarket aisle, with any
ingredient matching a pantry staple dropped. Nothing is stored, so editing
servings or a recipe can never leave a stale shopping quantity behind.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..models import Meal, PantryStaple, PlanEntry
from .formatting import format_quantity, format_ratio, format_unit

AISLE_ORDER: tuple[str, ...] = (
    "Produce",
    "Meat & Seafood",
    "Dairy & Eggs",
    "Bakery",
    "Pantry",
    "Frozen",
    "Other",
)

_AISLE_RANK = {aisle: rank for rank, aisle in enumerate(AISLE_ORDER)}


def normalize_name(name: str) -> str:
    """Case- and whitespace-insensitive ingredient identity."""
    return " ".join((name or "").strip().lower().split())


@dataclass
class ShoppingLine:
    name: str
    unit: str
    quantity: float
    meals: list[str] = field(default_factory=list)

    @property
    def quantity_text(self) -> str:
        return format_quantity(self.quantity)

    @property
    def unit_text(self) -> str:
        return format_unit(self.quantity, self.unit)

    @property
    def amount_text(self) -> str:
        unit = self.unit_text
        return f"{self.quantity_text} {unit}".strip()

    @property
    def meals_text(self) -> str:
        return ", ".join(self.meals)


@dataclass
class AisleGroup:
    aisle: str
    lines: list[ShoppingLine]

    @property
    def count(self) -> int:
        return len(self.lines)


@dataclass
class ShoppingList:
    groups: list[AisleGroup]
    planned_entries: int
    hidden_staples: list[str]

    @property
    def total_lines(self) -> int:
        return sum(group.count for group in self.groups)

    @property
    def aisle_count(self) -> int:
        return len(self.groups)

    @property
    def is_empty(self) -> bool:
        return self.total_lines == 0


def _sorted_groups(buckets: dict[tuple[str, str, str], ShoppingLine]) -> list[AisleGroup]:
    by_aisle: dict[str, list[ShoppingLine]] = {}
    for (_, _, aisle), line in buckets.items():
        by_aisle.setdefault(aisle, []).append(line)
    groups = [
        AisleGroup(aisle=aisle, lines=sorted(lines, key=lambda line: line.name.lower()))
        for aisle, lines in by_aisle.items()
    ]
    groups.sort(key=lambda group: (_AISLE_RANK.get(group.aisle, len(AISLE_ORDER)), group.aisle))
    return groups


def load_week_entries(db: Session, household_id: int, monday: date) -> list[PlanEntry]:
    """Every planned meal inside the given Monday..Sunday week."""
    start = monday
    end = monday + timedelta(days=7)
    statement = (
        select(PlanEntry)
        .where(
            PlanEntry.household_id == household_id,
            PlanEntry.plan_date >= start,
            PlanEntry.plan_date < end,
        )
        .options(selectinload(PlanEntry.meal).selectinload(Meal.ingredients))
        .order_by(PlanEntry.plan_date, PlanEntry.slot)
    )
    return list(db.execute(statement).scalars().all())


def load_staples(db: Session, household_id: int) -> list[PantryStaple]:
    statement = (
        select(PantryStaple)
        .where(PantryStaple.household_id == household_id)
        .order_by(PantryStaple.name)
    )
    return list(db.execute(statement).scalars().all())


def build_shopping_list(db: Session, household_id: int, monday: date) -> ShoppingList:
    entries = load_week_entries(db, household_id, monday)
    staples = load_staples(db, household_id)
    staple_names = {staple.normalized_name for staple in staples}

    buckets: dict[tuple[str, str, str], ShoppingLine] = {}
    hidden_staples: list[str] = []

    for entry in entries:
        meal = entry.meal
        if meal is None:
            continue
        base = meal.base_servings or 1
        ratio = entry.servings / base
        for ingredient in meal.ingredients:
            normalized = normalize_name(ingredient.name)
            unit = (ingredient.unit or "").strip()
            if normalized in staple_names:
                if ingredient.name.strip() not in hidden_staples:
                    hidden_staples.append(ingredient.name.strip())
                continue
            key = (normalized, unit.lower(), ingredient.aisle)
            line = buckets.get(key)
            if line is None:
                line = ShoppingLine(name=ingredient.name.strip(), unit=unit, quantity=0.0)
                buckets[key] = line
            line.quantity += ingredient.quantity * ratio
            if meal.name not in line.meals:
                line.meals.append(meal.name)

    return ShoppingList(
        groups=_sorted_groups(buckets),
        planned_entries=len(entries),
        hidden_staples=sorted(hidden_staples),
    )


@dataclass
class PlanCell:
    """One grid cell: the planned meal (if any) plus its scaling label."""

    entry: PlanEntry | None = None
    meal: Meal | None = None
    ratio_text: str = ""

    @property
    def is_filled(self) -> bool:
        return self.entry is not None and self.meal is not None


def build_plan_cells(db: Session, household_id: int, monday: date) -> dict[tuple[date, str], PlanCell]:
    cells: dict[tuple[date, str], PlanCell] = {}
    for entry in load_week_entries(db, household_id, monday):
        if entry.meal is None:
            continue
        cells[(entry.plan_date, entry.slot)] = PlanCell(
            entry=entry,
            meal=entry.meal,
            ratio_text=format_ratio(entry.servings, entry.meal.base_servings),
        )
    return cells
