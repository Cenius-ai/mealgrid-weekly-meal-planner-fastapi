"""Server-stored sessions: opaque tokens in the `sessions` table.

The cookie carries only the random token; all state lives server-side, so a
sign-out genuinely invalidates the session and nothing sensitive is readable
from the cookie.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .db import SessionLocal
from .deps import CurrentUser
from .models import User, UserSession, utcnow
from .security import new_session_token


def load_current_user(token: str) -> Optional[CurrentUser]:
    """Resolve a session cookie to a user, expiring stale rows as we go."""
    if not token:
        return None
    with SessionLocal() as db:
        row = db.execute(
            select(UserSession, User)
            .join(User, UserSession.user_id == User.id)
            .where(UserSession.id == token)
        ).first()
        if row is None:
            return None
        session_row, user = row
        if session_row.expires_at <= utcnow():
            db.delete(session_row)
            db.commit()
            return None
        return CurrentUser(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            household_id=user.household_id,
        )


def create_session(db: Session, user: User) -> str:
    """Create a fresh session row and return its opaque token."""
    token = new_session_token()
    db.add(
        UserSession(
            id=token,
            user_id=user.id,
            expires_at=utcnow() + timedelta(days=settings.session_days),
        )
    )
    return token


def destroy_session(db: Session, token: str) -> None:
    if not token:
        return
    row = db.get(UserSession, token)
    if row is not None:
        db.delete(row)


def session_cookie_kwargs() -> dict:
    return {
        "key": settings.session_cookie,
        "httponly": True,
        "samesite": "lax",
        "secure": settings.secure_cookies,
        "path": "/",
        "max_age": settings.session_days * 24 * 60 * 60,
    }
