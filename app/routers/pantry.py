"""Pantry staples: the ingredients a household always has at home.

Staples are excluded from the shopping list by normalized (lowercased,
whitespace-folded) name, so "Olive Oil" and "olive oil" are the same staple.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import CurrentUser, require_user, verified_form
from ..models import PantryStaple
from ..services.shopping import load_staples, normalize_name
from ..templating import render

router = APIRouter()

MAX_STAPLE_LENGTH = 120


def _pantry_context(staples: list[PantryStaple], name_value: str = "", **extra) -> dict:
    context = {
        "staples": staples,
        "name_value": name_value,
        "errors": {},
        "page_title": "Pantry staples \u2014 Mealgrid",
        "nav_active": "pantry",
        "max_length": MAX_STAPLE_LENGTH,
    }
    context.update(extra)
    return context


@router.get("/pantry")
def pantry_page(
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    staples = load_staples(db, user.household_id)
    return render(request, "pantry.html", **_pantry_context(staples))


@router.post("/pantry")
async def add_staple(
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    form = await verified_form(request)
    name = " ".join(str(form.get("name", "")).split())
    staples = load_staples(db, user.household_id)

    errors: dict[str, str] = {}
    normalized = normalize_name(name)
    if not name:
        errors["name"] = "Please enter a staple name"
    elif len(name) > MAX_STAPLE_LENGTH:
        errors["name"] = f"Please keep staple names to {MAX_STAPLE_LENGTH} characters or fewer"
    elif normalized in {staple.normalized_name for staple in staples}:
        errors["name"] = f"{name} is already in your pantry"

    if errors:
        return render(
            request,
            "pantry.html",
            status_code=400,
            **_pantry_context(staples, name, errors=errors),
        )

    db.add(
        PantryStaple(
            household_id=user.household_id,
            name=name,
            normalized_name=normalized,
        )
    )
    db.commit()
    return RedirectResponse("/pantry", status_code=303)


@router.post("/pantry/{staple_id}/delete")
async def remove_staple(
    staple_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    await verified_form(request)
    staple = db.execute(
        select(PantryStaple).where(
            PantryStaple.id == staple_id,
            PantryStaple.household_id == user.household_id,
        )
    ).scalars().first()
    if staple is None:
        raise HTTPException(status_code=404, detail="Staple not found")
    db.delete(staple)
    db.commit()
    return RedirectResponse("/pantry", status_code=303)
