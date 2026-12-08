"""A one-page web UI: upload a transcript, get notes and an email draft."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .render import to_markdown
from .summarizers import ClaudeSummarizer, HeuristicSummarizer, Summarizer, SummaryError, summarize
from .transcript import AUDIO_EXTENSIONS, TranscriptError, load, load_text

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
STATIC = Path(__file__).parent / "static"


def create_app(summarizer: Summarizer) -> FastAPI:
    app = FastAPI(title="meeting-notes-agent", docs_url=None, redoc_url=None)

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/healthz")
    def health() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/api/notes")
    async def notes(file: UploadFile) -> dict[str, Any]:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, f"File is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
        name = Path(file.filename or "upload.txt").name
        try:
            if Path(name).suffix.lower() in AUDIO_EXTENSIONS:
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / name
                    path.write_bytes(data)
                    transcript = load(path)
            else:
                transcript = load_text(name, data.decode("utf-8-sig", errors="replace"))
            result = summarize(transcript, summarizer)
        except TranscriptError as exc:
            raise HTTPException(400, str(exc)) from exc
        except SummaryError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"notes": result.model_dump(), "markdown": to_markdown(result)}

    return app


def build_app() -> FastAPI:
    mode = os.environ.get("LLM_MODE", "auto")
    use_claude = mode == "claude" or (mode == "auto" and bool(os.environ.get("ANTHROPIC_API_KEY")))
    summarizer: Summarizer = ClaudeSummarizer(model=os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")) \
        if use_claude else HeuristicSummarizer()
    return create_app(summarizer)
