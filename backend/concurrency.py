"""Concurrent work shared by analysis phases and provider samples."""
import asyncio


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
