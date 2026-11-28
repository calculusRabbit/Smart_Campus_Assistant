import math
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

SEARCH_LIMIT = 20
SEARCH_WINDOW_SECONDS = 60


class SlidingWindow:
    # thread-safe sliding-window counter (per process, not shared between workers)

    def __init__(self, limit: int, seconds: int) -> None:
        self.limit = limit
        self.seconds = seconds
        self._hits: deque[float] = deque()
        self._lock = threading.Lock()

    def reserve(self) -> int:
        # take a slot and return 0, or return time (in s) until one frees up
        now = time.monotonic()

        with self._lock:
            while self._hits and now - self._hits[0] >= self.seconds:
                self._hits.popleft()

            if len(self._hits) >= self.limit:
                return max(1, math.ceil(self.seconds - (now - self._hits[0])))

            self._hits.append(now)

            return 0


_search_hits: dict[str, deque[float]] = {}
_search_lock = threading.Lock()


def limit_institution_search(request: Request) -> None:
    # per-client cap (each uncached search takes up some of API quota)
    client = request.client.host if request.client else "unknown"
    now = time.monotonic()

    with _search_lock:
        hits = _search_hits.setdefault(client, deque())

        while hits and now - hits[0] > SEARCH_WINDOW_SECONDS:
            hits.popleft()

        if len(hits) >= SEARCH_LIMIT:
            raise HTTPException(
                429,
                "Too many institution searches. Wait a minute and try again.",
                headers={"Retry-After": str(SEARCH_WINDOW_SECONDS)},
            )

        hits.append(now)

        # drop idle clients so the dict cannot grow without bound
        if len(_search_hits) > 10_000:
            idle = [
                key
                for key, value in _search_hits.items()
                if not value or now - value[-1] > SEARCH_WINDOW_SECONDS
            ]

            for key in idle:
                del _search_hits[key]