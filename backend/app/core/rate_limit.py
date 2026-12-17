"""Thread-safe in-memory sliding-window rate limiter for local/single-worker protection.

Limitation notice: This in-memory limiter tracks buckets per process memory and is NOT
suitable as a distributed multi-worker production rate limiter (a shared store such as
Redis is required when horizontally scaling multiple API workers).
"""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque

from fastapi import Request, status

from app.core.exceptions import AppError


class InMemoryRateLimiter:
    """Per-bucket sliding-window rate limiter backed by process memory."""

    def __init__(self) -> None:
        self._events: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check_limit(
        self,
        *,
        bucket: str,
        key: str,
        max_requests: int,
        window_seconds: int = 60,
    ) -> None:
        """Record a hit or raise `429 RATE_LIMITED` if the sliding window is exceeded."""
        now = time.monotonic()
        cutoff = now - window_seconds
        composite_key = (bucket, key)

        with self._lock:
            q = self._events[composite_key]
            while q and q[0] <= cutoff:
                q.popleft()

            if len(q) >= max_requests:
                retry_after = max(1, math.ceil(q[0] + window_seconds - now))
                raise AppError(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    code="RATE_LIMITED",
                    message="Too many requests. Please wait before trying again.",
                    details={"retry_after_sec": retry_after},
                    headers={"Retry-After": str(retry_after)},
                )

            q.append(now)

    def clear(self) -> None:
        """Reset all tracked windows (useful in isolated tests)."""
        with self._lock:
            self._events.clear()


def extract_client_ip(request: Request) -> str:
    """Resolve direct peer IP safely without trusting spoofable forwarding headers."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def enforce_rate_limit(
    request: Request,
    *,
    bucket: str,
    key: str,
    max_requests: int,
    window_seconds: int = 60,
) -> None:
    """Apply configured app-level rate limit if a limiter is attached to `app.state`."""
    limiter = getattr(request.app.state, "rate_limiter", None)
    if isinstance(limiter, InMemoryRateLimiter):
        limiter.check_limit(
            bucket=bucket,
            key=key,
            max_requests=max_requests,
            window_seconds=window_seconds,
        )
