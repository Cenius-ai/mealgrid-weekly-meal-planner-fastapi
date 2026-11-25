"""Jinja2 environment plus one `render` helper that injects shared context."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from .services.formatting import format_quantity, format_ratio, format_unit
from .services.week import current_monday

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.globals.update(
    format_quantity=format_quantity,
    format_unit=format_unit,
    format_ratio=format_ratio,
)


def render(request: Request, template_name: str, *, status_code: int = 200, **context):
    """Render a page with the context every template expects."""
    payload = {
        "request": request,
        "user": getattr(request.state, "user", None),
        "csrf_token": getattr(request.state, "csrf_token", ""),
        "current_monday": current_monday().isoformat(),
        "today": date.today(),
        "nav_active": "",
        "page_title": "Mealgrid Weekly Meal Planner",
    }
    payload.update(context)
    return templates.TemplateResponse(request, template_name, payload, status_code=status_code)
