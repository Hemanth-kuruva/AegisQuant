"""Per-client re-entrant locking to guarantee thread-safe concurrent transactions."""

import threading
from contextlib import contextmanager
from typing import Dict, Iterator


class ClientLockManager:
    """Provides isolated per-client locks without blocking unrelated clients."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._locks: Dict[str, threading.RLock] = {}

    def get_lock(self, client_id: str) -> threading.RLock:
        with self._guard:
            if client_id not in self._locks:
                self._locks[client_id] = threading.RLock()
            return self._locks[client_id]

    @contextmanager
    def acquire_client(self, client_id: str) -> Iterator[None]:
        lock = self.get_lock(client_id)
        lock.acquire()
        try:
            yield
        finally:
            lock.release()
