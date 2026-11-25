"""Root entry point so `uvicorn main:app` works as documented."""

from app.main import app

__all__ = ["app"]
