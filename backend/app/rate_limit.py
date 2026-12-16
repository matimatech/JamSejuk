import time
from collections import deque
from threading import Lock


class SlidingWindowRateLimiter:
    """Lightweight in-memory per-IP rate limiter for 1-click feedback endpoint."""

    def __init__(self, max_requests: int = 10, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()
        self._last_gc = time.monotonic()

    def allow(self, client_key: str, now_monotonic: float | None = None) -> bool:
        now = now_monotonic if now_monotonic is not None else time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            if now - self._last_gc > self.window_seconds * 2:
                stale_keys = [
                    k for k, dq in self._hits.items() if not dq or dq[-1] <= cutoff
                ]
                for k in stale_keys:
                    del self._hits[k]
                self._last_gc = now

            bucket = self._hits.setdefault(client_key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                return False

            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
