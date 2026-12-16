"""Short-lived, one-use authorization for an exact Freefall task."""
from __future__ import annotations

import hashlib
import hmac
import threading
import time


class ApprovalGrant:
    """A task-bound capability created only after the user approves in the UI."""

    __slots__ = ("_task_digest", "_expires_at", "_used", "_lock")

    def __init__(self, task: str, ttl_seconds: float = 30.0) -> None:
        normalized = str(task or "").strip()
        if not normalized:
            raise ValueError("An approval cannot be issued for an empty task.")
        ttl = max(1.0, min(float(ttl_seconds), 60.0))
        self._task_digest = hashlib.sha256(normalized.encode("utf-8")).digest()
        self._expires_at = time.monotonic() + ttl
        self._used = False
        self._lock = threading.Lock()

    def consume(self, task: str) -> bool:
        """Consume once, only for the exact task, before its expiry deadline."""
        candidate = hashlib.sha256(str(task or "").strip().encode("utf-8")).digest()
        with self._lock:
            if self._used or time.monotonic() > self._expires_at:
                return False
            if not hmac.compare_digest(candidate, self._task_digest):
                return False
            self._used = True
            return True

