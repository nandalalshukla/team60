"""NFR-10: at most N messages per minute per session (in memory, single process)."""

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        q = self._hits[key]
        while q and now - q[0] > 60:  # drop hits older than the 1-minute window
            q.popleft()
        if len(q) >= self.per_minute:
            return False
        q.append(now)
        return True
