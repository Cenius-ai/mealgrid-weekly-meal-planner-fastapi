"""Kitchen dashboard: the current week reduced to the numbers that matter.

Everything on the page is derived from seeded household data — no invented
metrics: planned slots, servings on the grid, shopping items and aisle spread,
pantry staples that are being skipped, and what is coming up next.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import CurrentUser, require_user
from ..models import Meal
from ..services.shopping import build_shopping_list, load_staples, load_week_entries
from ..services.week import MONTH_SHORT, SLOTS, SLOT_LABELS, WEEKDAY_NAMES, build_week, current_monday
from ..templating import render

router = APIRouter()

TOTAL_SLOTS = 7 * len(SLOTS)
SLOT_RANK = {slot: rank for rank, slot in enumerate(SLOTS)}


@dataclass(frozen=True)
class UpNext:
    meal_name: str
    slot_label: str
    day_label: str
    servings: int


def _day_label(day: date, today: date) -> str:
    if day == today:
        return "Today"
    if day == today + timedelta(days=1):
        return "Tomorrow"
    return f"{WEEKDAY_NAMES[day.weekday()]} {day.day} {MONTH_SHORT[day.month - 1]}"


def _delta_note(current: int, previous: int) -> str:
    if current == previous:
        return "same as last week"
    if current > previous:
        return f"+{current - previous} vs last week"
    return f"\u2212{previous - current} vs last week"


@router.get("/dashboard")
def dashboard_page(
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    today = date.today()
    monday = current_monday(today)
    week = build_week(monday, today)

    entries = load_week_entries(db, user.household_id, monday)
    previous_entries = load_week_entries(db, user.household_id, monday - timedelta(days=7))

    planned = len(entries)
    servings_total = sum(entry.servings for entry in entries)
    avg_servings = round(servings_total / planned, 1) if planned else 0

    shopping = build_shopping_list(db, user.household_id, monday)
    staples = load_staples(db, user.household_id)

    library_count = db.execute(
        select(func.count()).select_from(Meal).where(Meal.household_id == user.household_id)
    ).scalar_one()
    library_preview = list(
        db.execute(
            select(Meal)
            .where(Meal.household_id == user.household_id)
            .order_by(Meal.name)
            .limit(4)
        ).scalars().all()
    )

    ordered = sorted(entries, key=lambda entry: (entry.plan_date, SLOT_RANK.get(entry.slot, 99)))
    upcoming = [entry for entry in ordered if entry.plan_date >= today] or ordered
    up_next = [
        UpNext(
            meal_name=entry.meal.name,
            slot_label=SLOT_LABELS.get(entry.slot, entry.slot),
            day_label=_day_label(entry.plan_date, today),
            servings=entry.servings,
        )
        for entry in upcoming[:4]
    ]

    aisle_rows = [{"aisle": group.aisle, "count": group.count} for group in shopping.groups]
    max_aisle = max((row["count"] for row in aisle_rows), default=1)

    return render(
        request,
        "dashboard.html",
        page_title="Dashboard \u2014 Mealgrid Weekly Meal Planner",
        nav_active="dashboard",
        week=week,
        planned=planned,
        open_slots=TOTAL_SLOTS - planned,
        total_slots=TOTAL_SLOTS,
        servings_total=servings_total,
        avg_servings=avg_servings,
        planned_delta=_delta_note(planned, len(previous_entries)),
        shopping=shopping,
        staples=staples,
        hidden_staples=shopping.hidden_staples,
        library_count=library_count,
        library_preview=library_preview,
        up_next=up_next,
        aisle_rows=aisle_rows,
        max_aisle=max_aisle,
    )
