"""Loopback-only application host. Credentials never cross the local API."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .jev import MODEL

APP_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = APP_ROOT.parents[1]
DIST = APP_ROOT / "web" / "dist"
ANALYSIS_TIMEOUT = 305.0
BODY_LIMIT = 40_000
active_analyses = 0

# The workspace's private configuration is outside the delivered source tree.
config = os.environ.get("PASSAGE_CONFIG_FILE")
load_dotenv(Path(config) if config else WORKSPACE / "work" / "passage.env", override=False)
load_dotenv(APP_ROOT / ".env", override=False)

app = FastAPI(title="Passage", docs_url=None, redoc_url=None, openapi_url=None)


class AnalysisInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    passage: str = Field(min_length=1, max_length=6000)
    goal: str = Field(default="", max_length=1000)
    known_concepts: str = Field(default="", max_length=1500)
    presentation: Literal["visible", "spoken"] = "visible"
    reading_grade: int = Field(default=6, ge=1, le=12)
    capacity: int = Field(default=4, ge=1, le=5)

    @field_validator("passage")
    @classmethod
    def meaningful_passage(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter a sentence or passage to analyze.")
        if any(ord(char) < 32 and char not in "\r\n\t" for char in value):
            raise ValueError("Remove control characters from the passage.")
        return value


def get_api_key() -> str:
    return os.environ.get("TYPESAFE_API_KEY", "").strip()


def parser_ready() -> bool:
    return importlib.util.find_spec("en_core_web_sm") is not None


async def run_analysis(payload: dict, key: str) -> dict:
    from .analysis import analyze
    return await analyze(payload, key)


def error_response(code: str, message: str, status: int) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


@app.middleware("http")
async def local_only(request: Request, call_next):
    try:
        host = urlsplit("http://" + request.headers.get("host", "")).hostname
    except ValueError:
        host = None
    if host not in {"127.0.0.1", "localhost", "::1"}:
        return error_response("invalid_host", "Passage is available on localhost only.", 400)
    origin = request.headers.get("origin")
    expected = f"{request.url.scheme}://{request.url.netloc}"
    if request.method not in {"GET", "HEAD"} and origin and origin != expected:
        return error_response("invalid_origin", "Open Passage directly on this computer to analyze text.", 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    return response


@app.get("/api/health")
async def health():
    return {"app": "passage", "status": "ok", "key_configured": bool(get_api_key()),
            "parser_ready": parser_ready(), "model": MODEL}


async def await_disconnect(request: Request):
    # The body is already consumed. Await the ASGI disconnect directly: polling
    # is_disconnected uses an AnyIO cancellation scope that can swallow a task's
    # one-shot cancellation during response cleanup.
    while True:
        if (await request.receive())["type"] == "http.disconnect":
            return


@app.post("/api/analyze")
async def analyze_request(request: Request):
    global active_analyses
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        return error_response("content_type", "Send the passage as JSON.", 415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > BODY_LIMIT:
            return error_response("too_large", "This request is too large. Use a passage under 6,000 characters.", 413)
        body.extend(chunk)
    try:
        payload = AnalysisInput.model_validate(json.loads(body))
    except (ValueError, ValidationError, UnicodeDecodeError, RecursionError):
        return error_response("invalid_input", "Check your inputs: enter 1–6,000 characters, choose 1–5 slots and reading grade 1–12, and keep learner notes under 1,500 characters.", 422)
    key = get_api_key()
    if not key:
        return error_response("missing_key", "The Jev API key is not configured. Add it to the local configuration and restart Passage.", 503)
    if not parser_ready():
        return error_response("missing_parser", "The English language parser is not installed. Run Setup.command and restart Passage.", 503)
    if active_analyses >= 2:
        return error_response("busy", "Two analyses are already running. Cancel one or wait a moment.", 503)

    active_analyses += 1
    analysis_task = asyncio.create_task(run_analysis(payload.model_dump(), key))
    disconnect_task = asyncio.create_task(await_disconnect(request))
    try:
        async with asyncio.timeout(ANALYSIS_TIMEOUT):
            done, _ = await asyncio.wait({analysis_task, disconnect_task}, return_when=asyncio.FIRST_COMPLETED)
            if analysis_task in done:
                return JSONResponse(analysis_task.result())
            return error_response("cancelled", "Analysis canceled.", 499)
    except TimeoutError:
        return error_response("timeout", "Analysis took too long. Try a shorter passage or retry in a moment.", 504)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        from .errors import AnalysisError
        if isinstance(exc, AnalysisError):
            return error_response(exc.code, exc.message, exc.status)
        # Never serialize provider exceptions: they can contain headers or content.
        return error_response("analysis_failed", "The analysis could not be completed. Your text is still here; please try again.", 500)
    finally:
        for task in (analysis_task, disconnect_task):
            if not task.done():
                task.cancel()
        try:
            await asyncio.gather(analysis_task, disconnect_task, return_exceptions=True)
        finally:
            # Middleware cancellation can interrupt the cleanup await as well.
            active_analyses -= 1


@app.get("/")
async def index():
    if not (DIST / "index.html").is_file():
        return error_response("frontend_missing", "Build the interface with Setup.command, then restart Passage.", 503)
    return FileResponse(DIST / "index.html")


# Explicit static mount: private configuration, source, and docs are never served.
app.mount("/assets", StaticFiles(directory=DIST / "assets", check_dir=False), name="assets")
