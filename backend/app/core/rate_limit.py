"""In-memory sliding-window rate limiter.

Kept deliberately small: this is a single-process lab server. The count of
recent attempts is held per key (identifier/IP) and a `RateLimitExceeded`
exception is raised when the window is full. A process restart resets the
state, which is acceptable for a local educational platform.
"""

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field


class RateLimitExceeded(Exception):
    """Raised when a client exceeds the allowed attempts in a window."""


@dataclass
class _Bucket:
    limit: int = 0
    window_seconds: float = 0.0
    attempts: deque[float] = field(default_factory=deque)


class SlidingWindowRateLimiter:
    """Allow `limit` attempts per `window_seconds` per key."""

    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str], _Bucket] = defaultdict(_Bucket)

    def check(self, scope: str, key: str, limit: int, window_seconds: float) -> None:
        """Purge stale attempts, then raise if the window is full."""
        bucket = self._buckets[(scope, key)]
        bucket.limit = limit
        bucket.window_seconds = window_seconds
        now = time.monotonic()
        cutoff = now - window_seconds
        while bucket.attempts and bucket.attempts[0] <= cutoff:
            bucket.attempts.popleft()
        if len(bucket.attempts) >= bucket.limit:
            raise RateLimitExceeded(
                f"Too many attempts. Try again in {int(window_seconds)} seconds."
            )
        bucket.attempts.append(now)


login_limiter = SlidingWindowRateLimiter()
