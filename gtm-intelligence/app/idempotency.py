import threading
from typing import Protocol

import redis

from app.config import settings

TTL_SECONDS = 24 * 60 * 60


class IdempotencyStore(Protocol):
    def claim(self, key: str) -> bool:
        """Return True if this is the first time the key is seen."""
        ...

    def release(self, key: str) -> None:
        """Forget a key so a failed event can be retried."""
        ...


class MemoryIdempotencyStore:
    def __init__(self) -> None:
        self._keys: set[str] = set()
        self._lock = threading.Lock()

    def claim(self, key: str) -> bool:
        with self._lock:
            if key in self._keys:
                return False
            self._keys.add(key)
            return True

    def release(self, key: str) -> None:
        with self._lock:
            self._keys.discard(key)


class RedisIdempotencyStore:
    def __init__(self, url: str) -> None:
        self._client = redis.Redis.from_url(url)

    def claim(self, key: str) -> bool:
        # SET NX is atomic: only one caller can create the key.
        return bool(self._client.set(f"idem:{key}", "1", nx=True, ex=TTL_SECONDS))

    def release(self, key: str) -> None:
        self._client.delete(f"idem:{key}")


_store: IdempotencyStore | None = None


def get_idempotency_store() -> IdempotencyStore:
    global _store
    if _store is None:
        if settings.idempotency_backend == "memory":
            _store = MemoryIdempotencyStore()
        else:
            _store = RedisIdempotencyStore(settings.redis_url)
    return _store
