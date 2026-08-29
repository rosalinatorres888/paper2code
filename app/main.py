"""FastAPI app. The browser talks to this; only this talks to Anthropic."""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .arxiv import ArxivError, ArxivUnavailable, fetch_paper
from .claude import extract
from .config import Settings, get_settings
from .schema import ExtractRequest, ExtractResponse, Source

log = logging.getLogger("paper2code")

@asynccontextmanager
async def lifespan(_: FastAPI):
    """Validate credentials when the server starts, not when a request arrives.

    Import stays side-effect free so the app is testable without a real key.
    """
    get_settings()
    yield


app = FastAPI(
    title="paper2code",
    version="0.1.0",
    description="Paper → runnable code. The Anthropic key stays on the server.",
    lifespan=lifespan,
)

# Origins come straight from the environment so importing this module never
# requires a key. The key itself is validated in lifespan and per request.
_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000"
    ).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    # Explicit origins, never ["*"] — a wildcard here would let any site on the
    # internet spend your API budget through this backend.
    allow_origins=_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

STATIC = Path(__file__).resolve().parent.parent / "static"


@app.get("/health")
async def health(settings: Settings = Depends(get_settings)) -> dict:
    # Report that a key is configured — never any part of its value.
    return {"status": "ok", "model": settings.claude_model,
            "key_configured": bool(settings.anthropic_api_key)}


@app.get("/")
async def index() -> FileResponse:
    page = STATIC / "index.html"
    if not page.exists():
        raise HTTPException(404, "static/index.html is missing")
    return FileResponse(page)


@app.post("/api/extract", response_model=ExtractResponse)
async def api_extract(req: ExtractRequest,
                      settings: Settings = Depends(get_settings)) -> ExtractResponse:
    if req.arxiv_url:
        try:
            paper = await fetch_paper(req.arxiv_url)
        except ArxivUnavailable as exc:
            # Upstream is down — the request was fine. Must be checked before
            # ArxivError, since it is a subclass.
            raise HTTPException(503, str(exc)) from exc
        except ArxivError as exc:
            raise HTTPException(400, str(exc)) from exc
        context, grounded = paper.as_prompt_context(), True
        source = Source(kind="arxiv", title=paper.title, url=paper.url, grounded=True)
    else:
        context, grounded = req.raw_text or "", True
        source = Source(kind="pasted_text", grounded=True)

    try:
        data = await extract(req, context, grounded, settings)
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - never leak internals to the client
        log.exception("extraction failed")
        raise HTTPException(502, "Extraction failed. See server logs.") from exc

    return ExtractResponse(
        summary=data["summary"],
        key_contribution=data["key_contribution"],
        gotchas=data.get("gotchas", []),
        algorithm_steps=data.get("algorithm_steps", []),
        filename=data.get("filename", "implementation.py"),
        code=data["code"],
        tests=data.get("tests") or None,
        source=source,
    )
