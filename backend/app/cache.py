from threading import RLock
from typing import Any
from cachetools import TTLCache


class InMemoryApiCache:
    """Thread-safe in-memory TTL cache (<1 MB footprint for 9 cities x 3 activities)."""

    def __init__(self, maxsize: int = 128, ttl_seconds: int = 600) -> None:
        self._cache: TTLCache[str, Any] = TTLCache(maxsize=maxsize, ttl=ttl_seconds)
        self._lock = RLock()

    def get(self, key: str) -> Any | None:
        with self._lock:
            return self._cache.get(key)

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._cache[key] = value

    def clear(self) -> int:
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            return count

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._cache)
