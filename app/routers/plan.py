"""The weekly breakfast / lunch / dinner grid and its mutations."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import CurrentUser, require_user, verified_form
from ..models import Meal, PlanEntry
from ..services.shopping import build_plan_cells
from ..services.week import SLOTS, monday_of, resolve_week
from ..templating import render

router = APIRouter()

TOTAL_CELLS = 7 * len(SLOTS)

PLAN_NOTICES: dict[str, str] = {
    "invalid-form": "That plan change could not be applied. Pick a meal from the list and try again.",
    "servings": "Servings must be a whole number between 1 and 24.",
    "not-found": "That planned meal no longer exists, so the grid has been refreshed.",
}

MIN_SERVINGS = 1
MAX_SERVINGS = 24


def _week_url(plan_date: date) -> str:
    return f"/?week={monday_of(plan_date).isoformat()}"


@router.get("/")
def plan_page(
    request: Request,
    week: str | None = None,
    notice: str | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    selected, invalid_week = resolve_week(week)
    cells = build_plan_cells(db, user.household_id, selected.monday)
    meals = list(
        db.execute(
            select(Meal).where(Meal.household_id == user.household_id).order_by(Meal.name)
        ).scalars().all()
    )
    filled = [cell for cell in cells.values() if cell.is_filled]
    planned_count = len(filled)
    servings_total = sum(cell.entry.servings for cell in filled if cell.entry is not None)

    return render(
        request,
        "plan.html",
        page_title=f"Week of {selected.label} \u2014 Mealgrid",
        nav_active="plan",
        week=selected,
        cells=cells,
        meals=meals,
        slots=SLOTS,
        planned_count=planned_count,
        open_count=TOTAL_CELLS - planned_count,
        servings_total=servings_total,
        invalid_week=invalid_week,
        notice=PLAN_NOTICES.get(notice or "", ""),
        min_servings=MIN_SERVINGS,
        max_servings=MAX_SERVINGS,
    )


def _parse_servings(raw: str) -> int | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        value = int(text)
    except ValueError:
        return None
    if value < MIN_SERVINGS or value > MAX_SERVINGS:
        return None
    return value


@router.post("/plan")
async def add_plan_entry(
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    form = await verified_form(request)
    plan_date_raw = str(form.get("plan_date", "")).strip()
    slot = str(form.get("slot", "")).strip().lower()
    meal_id_raw = str(form.get("meal_id", "")).strip()
    servings_raw = str(form.get("servings", "")).strip()

    try:
        plan_date = date.fromisoformat(plan_date_raw)
    except (ValueError, TypeError):
        return RedirectResponse("/?notice=invalid-form", status_code=303)

    back = _week_url(plan_date)
    if slot not in SLOTS:
        return RedirectResponse(f"{back}&notice=invalid-form", status_code=303)

    meal: Meal | None = None
    if meal_id_raw.isdigit():
        candidate = db.get(Meal, int(meal_id_raw))
        if candidate is not None and candidate.household_id == user.household_id:
            meal = candidate
    if meal is None:
        return RedirectResponse(f"{back}&notice=invalid-form", status_code=303)

    servings = _parse_servings(servings_raw) or meal.base_servings
    if not (MIN_SERVINGS <= servings <= MAX_SERVINGS):
        return RedirectResponse(f"{back}&notice=servings", status_code=303)

    existing = db.execute(
        select(PlanEntry).where(
            PlanEntry.household_id == user.household_id,
            PlanEntry.plan_date == plan_date,
            PlanEntry.slot == slot,
        )
    ).scalars().first()

    if existing is None:
        db.add(
            PlanEntry(
                household_id=user.household_id,
                meal_id=meal.id,
                plan_date=plan_date,
                slot=slot,
                servings=servings,
            )
        )
    else:
        existing.meal_id = meal.id
        existing.servings = servings
    db.commit()
    return RedirectResponse(back, status_code=303)


def _scoped_entry(db: Session, entry_id: int, household_id: int) -> PlanEntry:
    entry = db.execute(
        select(PlanEntry).where(
            PlanEntry.id == entry_id,
            PlanEntry.household_id == household_id,
        )
    ).scalars().first()
    if entry is None:
        # Same response for "does not exist" and "belongs to someone else".
        raise HTTPException(status_code=404, detail="Planned meal not found")
    return entry


@router.post("/plan/{entry_id}/servings")
async def update_servings(
    entry_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    form = await verified_form(request)
    entry = _scoped_entry(db, entry_id, user.household_id)
    back = _week_url(entry.plan_date)

    servings = _parse_servings(str(form.get("servings", "")))
    if servings is None:
        return RedirectResponse(f"{back}&notice=servings", status_code=303)

    entry.servings = servings
    db.commit()
    return RedirectResponse(back, status_code=303)


@router.post("/plan/{entry_id}/delete")
async def delete_plan_entry(
    entry_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    await verified_form(request)
    entry = _scoped_entry(db, entry_id, user.household_id)
    back = _week_url(entry.plan_date)
    db.delete(entry)
    db.commit()
    return RedirectResponse(back, status_code=303)
