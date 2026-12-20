"""Thread-safe in-memory sliding-window rate limiter for local/single-worker protection.

Limitation notice: This in-memory limiter tracks buckets per process memory and is NOT
suitable as a distributed multi-worker production rate limiter (a shared store such as
Redis is required when horizontally scaling multiple API workers).
"""

from __future__ import annotations

import ipaddress
import math
import threading
import time
from collections import deque

from fastapi import Request, status

from app.core.exceptions import AppError

DEFAULT_RATE_LIMIT_MAX_KEYS = 10_000


class InMemoryRateLimiter:
    """Per-bucket sliding-window rate limiter backed by bounded process memory."""

    def __init__(self, *, max_keys: int = DEFAULT_RATE_LIMIT_MAX_KEYS) -> None:
        if max_keys < 1:
            raise ValueError("max_keys must be at least 1.")
        self._max_keys = max_keys
        self._events: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()

    def _prune_stale_unlocked(self, now: float) -> None:
        """Drop entries whose newest event has aged past 1 hour, then cap cardinality."""
        stale_cutoff = now - 3600.0
        stale_keys = [k for k, dq in self._events.items() if not dq or dq[-1] <= stale_cutoff]
        for k in stale_keys:
            del self._events[k]

        while len(self._events) >= self._max_keys:
            oldest_key = next(iter(self._events))
            del self._events[oldest_key]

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
            q = self._events.get(composite_key)
            if q is not None:
                while q and q[0] <= cutoff:
                    q.popleft()
                if not q:
                    del self._events[composite_key]
                    q = None

            if q is not None and len(q) >= max_requests:
                retry_after = max(1, math.ceil(q[0] + window_seconds - now))
                raise AppError(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    code="RATE_LIMITED",
                    message="Too many requests. Please wait before trying again.",
                    details={"retry_after_sec": retry_after},
                    headers={"Retry-After": str(retry_after)},
                )

            if q is None:
                if len(self._events) >= self._max_keys:
                    self._prune_stale_unlocked(now)
                q = deque()
                self._events[composite_key] = q
            else:
                # Refresh insertion order so active keys remain LRU-protected under eviction.
                self._events[composite_key] = self._events.pop(composite_key)

            q.append(now)

    def clear(self) -> None:
        """Reset all tracked windows (useful in isolated tests)."""
        with self._lock:
            self._events.clear()


def _parse_valid_ip(candidate: str) -> str | None:
    cleaned = candidate.strip()
    if not cleaned:
        return None
    try:
        return ipaddress.ip_address(cleaned).compressed
    except ValueError:
        return None


def extract_client_ip(request: Request, *, trusted_proxy_count: int | None = None) -> str:
    """Resolve client IP directly or via bounded right-to-left X-Forwarded-For trust.

    When `TRUSTED_PROXY_COUNT` is `0` (default), forwarding headers are ignored so direct
    callers cannot spoof rate-limit buckets. Behind reverse proxies (e.g., Render), setting
    `TRUSTED_PROXY_COUNT >= 1` inspects the rightmost proxy-appended IP entries strictly.
    """
    if trusted_proxy_count is None:
        app = request.scope.get("app")
        state = getattr(app, "state", None) if app is not None else None
        app_settings = getattr(state, "settings", None) if state is not None else None
        trusted_proxy_count = int(getattr(app_settings, "TRUSTED_PROXY_COUNT", 0) or 0)

    if trusted_proxy_count > 0:
        xff_raw = request.headers.get("X-Forwarded-For")
        if xff_raw:
            parsed_ips = [ip for part in xff_raw.split(",") if (ip := _parse_valid_ip(part)) is not None]
            if parsed_ips:
                idx = max(0, len(parsed_ips) - trusted_proxy_count)
                return parsed_ips[idx]

    if request.client and request.client.host:
        return _parse_valid_ip(request.client.host) or request.client.host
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
