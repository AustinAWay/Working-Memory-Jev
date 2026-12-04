"""Concurrent work shared by analysis phases and provider samples."""
import asyncio
from weakref import WeakValueDictionary


class LoopConcurrencyLimit:
    """Share permits among callers running on the same event loop."""

    def __init__(self, permits):
        self._permits = permits
        # A contended semaphore holds its loop. Retain it only while in use.
        self._semaphores = WeakValueDictionary()

    def semaphore(self):
        loop = asyncio.get_running_loop()
        semaphore = self._semaphores.get(loop)
        if semaphore is None:
            semaphore = asyncio.Semaphore(self._permits)
            self._semaphores[loop] = semaphore
        return semaphore


async def gather_or_cancel(coroutines):
    """Cancel and await siblings before propagating the first failure."""
    tasks = [asyncio.create_task(coroutine) for coroutine in coroutines]
    try:
        return await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
