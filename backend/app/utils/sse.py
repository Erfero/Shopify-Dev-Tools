import asyncio
from typing import AsyncGenerator

# Proxies (Render, Cloudflare, mobile carriers) cut connections that stay silent too long.
# An AI call can take more than a minute, so a comment line is sent while waiting.
_HEARTBEAT_SECONDS = 10
_HEARTBEAT = ": ping\n\n"


async def with_heartbeat(
    stream: AsyncGenerator[str, None], interval: float = _HEARTBEAT_SECONDS
) -> AsyncGenerator[str, None]:
    """Re-yield an SSE stream, inserting comment lines whenever it is silent for `interval` seconds."""
    pending: asyncio.Task | None = None
    try:
        while True:
            pending = asyncio.ensure_future(anext(stream))
            while not (await asyncio.wait({pending}, timeout=interval))[0]:
                yield _HEARTBEAT
            try:
                yield pending.result()
            except StopAsyncIteration:
                return
    finally:
        if pending and not pending.done():
            pending.cancel()
            await asyncio.gather(pending, return_exceptions=True)
        await stream.aclose()
