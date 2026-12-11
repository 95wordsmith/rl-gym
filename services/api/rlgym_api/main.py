"""ASGI entry point: ``uvicorn rlgym_api.main:app`` (or ``python -m rlgym_api``)."""

from __future__ import annotations

from .app import create_app

app = create_app()
