"""Small in-memory rate limiter (enough for a single server).

Used on login and sign-up to slow down password guessing and spam accounts.
"""

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request

from app.config import AUTH_RATE_LIMIT

WINDOW_SECONDS = 15 * 60
_hits: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def client_ip(request: Request) -> str:
    # uvicorn runs with --proxy-headers, so this is the real phone IP behind Caddy
    return request.client.host if request.client else "unknown"


def limit_auth(request: Request) -> None:
    key = f"{client_ip(request)}:{request.url.path}"
    now = time.monotonic()
    with _lock:
        hits = _hits[key]
        while hits and now - hits[0] > WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= AUTH_RATE_LIMIT:
            retry = int(WINDOW_SECONDS - (now - hits[0])) + 1
            raise HTTPException(
                status_code=429,
                detail=f"Too many attempts. Please try again in {max(1, retry // 60)} minute(s).",
                headers={"Retry-After": str(retry)},
            )
        hits.append(now)
