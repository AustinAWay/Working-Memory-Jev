"""Regression checks at the full ASGI boundary, including HTTP middleware."""

import asyncio
import importlib

import dotenv
import pytest


@pytest.fixture
def cancellation_server(monkeypatch):
    # Do not open the workspace's private configuration during these checks.
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: False)
    module = importlib.import_module("backend.server")
    monkeypatch.setattr(module, "get_api_key", lambda: "test-placeholder")
    monkeypatch.setattr(module, "parser_ready", lambda: True)
    monkeypatch.setattr(module, "active_analyses", 0)
    return module


async def exercise_cancellation(server, monkeypatch, *, disconnect):
    started = asyncio.Event()
    disconnected = asyncio.Event()
    analysis_cancelled = asyncio.Event()

    async def pending_analysis(*args):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            analysis_cancelled.set()

    monkeypatch.setattr(server, "run_analysis", pending_analysis)
    body_sent = False

    async def receive():
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {
                "type": "http.request",
                "body": b'{"passage":"Water flows downhill."}',
                "more_body": False,
            }
        await disconnected.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        pass

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/analyze",
        "raw_path": b"/api/analyze",
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"127.0.0.1:8765"),
            (b"content-type", b"application/json"),
        ],
        "server": ("127.0.0.1", 8765),
        "client": ("127.0.0.1", 12345),
    }
    request_task = asyncio.create_task(server.app(scope, receive, send))
    try:
        await asyncio.wait_for(started.wait(), timeout=1)
        assert server.active_analyses == 1
        if disconnect:
            # Model the ASGI message produced when a browser aborts its fetch.
            disconnected.set()
            await asyncio.wait_for(request_task, timeout=1)
        else:
            # Cancellation must pass through Starlette's middleware task group.
            request_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(request_task, timeout=1)

        assert analysis_cancelled.is_set(), "Underlying analysis survived cancellation"
        assert server.active_analyses == 0, "Cancellation permanently consumed an analysis slot"
    finally:
        if not request_task.done():
            request_task.cancel()
        await asyncio.gather(request_task, return_exceptions=True)


def test_http_disconnect_cancels_analysis_and_releases_slot(cancellation_server, monkeypatch):
    asyncio.run(exercise_cancellation(cancellation_server, monkeypatch, disconnect=True))


def test_outer_asgi_cancellation_releases_analysis_slot(cancellation_server, monkeypatch):
    asyncio.run(exercise_cancellation(cancellation_server, monkeypatch, disconnect=False))
