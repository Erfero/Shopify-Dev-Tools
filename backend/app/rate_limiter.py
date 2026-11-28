"""Simple in-memory rate limiter — no extra dependencies required."""
import hashlib
import time
from collections import defaultdict
from typing import Callable

from fastapi import Request, HTTPException


def _client_key(request: Request) -> str:
    """Identify the caller by account, or by IP when there is no token.

    request.client.host is the hosting proxy's address, identical for every user,
    so it must not be used alone.
    """
    authorization = request.headers.get("authorization", "")
    if authorization:
        return hashlib.sha256(authorization.encode()).hexdigest()
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "unknown")


def make_limiter(max_calls: int, window_seconds: int = 60) -> Callable:
    """Return a FastAPI dependency that limits `max_calls` per `window_seconds` per caller."""

    # { caller: [timestamps] }  — cleaned up on each call; one dict per limiter so that
    # uploads do not use up the generation quota
    buckets: dict[str, list[float]] = defaultdict(list)

    def _limit(request: Request) -> None:
        key = _client_key(request)
        now = time.monotonic()
        cutoff = now - window_seconds
        calls = [t for t in buckets[key] if t > cutoff]
        if len(calls) >= max_calls:
            raise HTTPException(
                status_code=429,
                detail=f"Trop de requêtes — maximum {max_calls} par {window_seconds}s. Réessayez dans un moment.",
            )
        calls.append(now)
        buckets[key] = calls

    return _limit


# Pre-built limiters used by routers
upload_limiter   = make_limiter(max_calls=20, window_seconds=60)   # 20 uploads/min
generate_limiter = make_limiter(max_calls=5,  window_seconds=60)   # 5 generations/min (heavy — up to 50 products each)
