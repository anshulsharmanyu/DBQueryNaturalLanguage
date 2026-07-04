import time

from fastapi import HTTPException, Request

WINDOW_SECONDS = 5 * 60
MAX_REQUESTS = 30

# Minimal in-memory fixed-window limiter, scoped to this single-process demo
# (no Redis/shared store) — just enough to bound OpenAI cost if left running.
_hits: dict[str, tuple[int, float]] = {}


def rate_limiter(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    count, window_start = _hits.get(ip, (0, now))

    if now - window_start > WINDOW_SECONDS:
        _hits[ip] = (1, now)
        return

    if count >= MAX_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail={"error": {"message": "Too many requests. Please wait a moment before trying again."}},
        )

    _hits[ip] = (count + 1, window_start)
