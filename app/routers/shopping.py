"""Week-scoped, aisle-grouped shopping list."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import CurrentUser, require_user
from ..services.shopping import build_shopping_list
from ..services.week import resolve_week
from ..templating import render

router = APIRouter()


@router.get("/shopping-list")
def shopping_list_page(
    request: Request,
    week: str | None = None,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_user),
) -> Response:
    selected, invalid_week = resolve_week(week)
    shopping = build_shopping_list(db, user.household_id, selected.monday)
    return render(
        request,
        "shopping.html",
        page_title=f"Shopping list for {selected.label} \u2014 Mealgrid",
        nav_active="shopping",
        week=selected,
        shopping=shopping,
        invalid_week=invalid_week,
    )
