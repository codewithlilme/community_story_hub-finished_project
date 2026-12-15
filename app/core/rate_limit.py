"""Small per-process fixed-window limiter for credential endpoints.

Production deployments with multiple workers should additionally enforce limits
at a shared gateway; this in-app guard is useful for local and single-instance use.
"""
from collections import defaultdict, deque
from time import monotonic

from fastapi import HTTPException, Request, status

WINDOW_SECONDS = 60


async def limit_auth_requests(request: Request) -> None:
    settings = request.app.state.settings
    if settings.environment == "testing":
        return
    client_ip = request.client.host if request.client else "unknown"
    bucket_key = f"{client_ip}:{request.url.path}"
    buckets = request.app.state.auth_rate_buckets
    now = monotonic()
    bucket = buckets[bucket_key]
    while bucket and bucket[0] <= now - WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= settings.auth_rate_limit_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication requests. Please try again shortly.",
            headers={"Retry-After": str(WINDOW_SECONDS)},
        )
    bucket.append(now)


def new_rate_buckets():
    return defaultdict(deque)
