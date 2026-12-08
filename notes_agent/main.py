"""ASGI entry point: `uvicorn notes_agent.main:app`."""

from .web import build_app

app = build_app()
