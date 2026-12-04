import asyncio

import httpx
import pytest

from backend.jev import JevClient, MODEL


QUESTIONS = {
    "q": {
        "type": "choice",
        "instructions": "Decide.",
        "criteria": {"present": "Evidence", "none": "No evidence", "unknown": "Uncertain"},
    }
}


def wire():
    return {
        "model": MODEL,
        "answers": {
            "q": {
                "type": "choice",
                "choice": "none",
                "probabilities": {"present": 0.0, "none": 1.0, "unknown": 0.0},
                "confidence": 1.0,
            }
        },
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("samples", [2, 5])
async def test_post_limiter_bounds_real_requests_across_clients(samples):
    active = 0
    peak = 0

    async def handler(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.01)
            return httpx.Response(200, json=wire())
        finally:
            active -= 1

    transport = httpx.MockTransport(handler)
    async with JevClient("unit-test-key", transport=transport, samples=samples) as first, JevClient(
        "unit-test-key", transport=transport, samples=samples
    ) as second:
        await asyncio.gather(
            first.evaluate({}, QUESTIONS),
            first.evaluate({}, QUESTIONS),
            second.evaluate({}, QUESTIONS),
            second.evaluate({}, QUESTIONS),
        )

    assert peak <= 4


@pytest.mark.asyncio
async def test_post_limiter_releases_permit_when_waiting_request_is_cancelled():
    active = 0
    started = asyncio.Event()
    release = asyncio.Event()

    async def handler(request):
        nonlocal active
        active += 1
        if active == 4:
            started.set()
        try:
            await release.wait()
            return httpx.Response(200, json=wire())
        finally:
            active -= 1

    async with JevClient("unit-test-key", transport=httpx.MockTransport(handler), samples=1) as client:
        holders = [asyncio.create_task(client.evaluate({"batch": i}, QUESTIONS)) for i in range(4)]
        await asyncio.wait_for(started.wait(), timeout=1)
        waiting = asyncio.create_task(client.evaluate({"batch": "waiting"}, QUESTIONS))
        await asyncio.sleep(0)
        waiting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiting
        release.set()
        await asyncio.gather(*holders)
        await client.evaluate({"batch": "after-cancel"}, QUESTIONS)


def test_clients_release_a_closed_event_loop_after_contention():
    import gc
    import weakref

    async def sample_in_loop():
        async def handler(request):
            await asyncio.sleep(0)
            return httpx.Response(200, json=wire())

        async with JevClient("unit-test-key", samples=5, transport=httpx.MockTransport(handler)) as client:
            await client.evaluate({}, QUESTIONS)
        return weakref.ref(asyncio.get_running_loop())

    loop = asyncio.run(sample_in_loop())
    gc.collect()
    assert loop() is None
