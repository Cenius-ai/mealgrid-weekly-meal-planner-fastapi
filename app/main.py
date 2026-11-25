"""Mealgrid — the FastAPI application.

One uvicorn process serves server-rendered Jinja2 pages over a single SQLite
file. Schema creation and the idempotent demo seed happen on the normal boot
path, so a bare `uvicorn main:app` on a fresh clone reaches a populated app.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings
from .db import SessionLocal, init_db
from .deps import CsrfFailure, LoginRequired
from .routers import auth, dashboard, pantry, plan, shopping
from .security import csrf_token_is_valid, issue_csrf_token
from .seed import seed_demo
from .sessions import load_current_user
from .templating import STATIC_DIR, render

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("mealgrid")

SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'self'; form-action 'self'; "
        "img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "font-src 'self'; connect-src 'self'; frame-ancestors 'none'"
    ),
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}

NOT_FOUND_MESSAGE = "We couldn't find that page. It may have been removed, or the link may be out of date."


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with SessionLocal() as db:
        created = seed_demo(db)
    summary = ", ".join(f"{key}={value}" for key, value in created.items())
    print(f"Mealgrid ready — {settings.database_url} | seed: {summary}", flush=True)
    yield


app = FastAPI(
    title="Mealgrid Weekly Meal Planner",
    summary="A self-hostable weekly meal planner",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.middleware("http")
async def mealgrid_context(request: Request, call_next):
    """Attach the CSRF token and signed-in user, then set security headers."""
    cookie_token = request.cookies.get(settings.csrf_cookie, "")
    csrf_token = cookie_token if csrf_token_is_valid(cookie_token) else issue_csrf_token()
    request.state.csrf_token = csrf_token

    request.state.user = None
    if not request.url.path.startswith("/static"):
        session_token = request.cookies.get(settings.session_cookie, "")
        if session_token:
            try:
                request.state.user = load_current_user(session_token)
            except Exception:  # pragma: no cover - defensive: a bad DB read must not 500 the shell
                logger.exception("Could not resolve session token")

    response = await call_next(request)

    if csrf_token != cookie_token:
        response.set_cookie(
            settings.csrf_cookie,
            csrf_token,
            max_age=settings.csrf_days * 24 * 60 * 60,
            httponly=True,
            samesite="lax",
            secure=settings.secure_cookies,
            path="/",
        )
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    return response


@app.exception_handler(LoginRequired)
async def login_required_handler(request: Request, exc: LoginRequired) -> Response:
    return RedirectResponse(f"/login?{urlencode({'next': exc.next_url})}", status_code=303)


@app.exception_handler(CsrfFailure)
async def csrf_failure_handler(request: Request, _exc: CsrfFailure) -> Response:
    return render(
        request,
        "error.html",
        status_code=400,
        page_title="That form expired \u2014 Mealgrid",
        heading="That form expired",
        message="Your form session expired before it was submitted. Reload the page and try again.",
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException) -> Response:
    if request.url.path.startswith("/static"):
        return Response(status_code=exc.status_code)

    if exc.status_code == 404:
        heading = "Page not found"
        message = NOT_FOUND_MESSAGE
    elif exc.status_code == 429:
        heading = "Too many requests"
        message = "Please wait a moment before trying again."
    elif exc.status_code in (401, 403):
        heading = "You can't open that"
        message = "Your account doesn't have access to this page."
    else:
        heading = "That request didn't work"
        message = "Please go back and try again."

    return render(
        request,
        "error.html",
        status_code=exc.status_code,
        page_title=f"{heading} \u2014 Mealgrid",
        heading=heading,
        message=message,
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, _exc: RequestValidationError) -> Response:
    return render(
        request,
        "error.html",
        status_code=400,
        page_title="That request didn't work \u2014 Mealgrid",
        heading="That request didn't work",
        message="Some of the details sent with that request were not valid. Go back and try again.",
    )


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(plan.router)
app.include_router(shopping.router)
app.include_router(pantry.router)


@app.get("/health", response_class=PlainTextResponse, include_in_schema=False)
def health() -> str:
    return "ok"


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")


@app.get("/favicon.svg", include_in_schema=False)
def favicon_svg() -> FileResponse:
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")
