import math
import threading
import time
from collections import deque
from collections.abc import Callable

from fastapi import HTTPException, Request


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


class KeyedLimiter:
    # sliding window per key (client IP, email, etc) - per process, bounded memory

    def __init__(self, limit: int, seconds: int, max_keys: int = 10_000) -> None:
        self.limit = limit
        self.seconds = seconds
        self.max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _current(self, key: str, now: float) -> deque[float]:
        hits = self._hits.setdefault(key, deque())

        while hits and now - hits[0] >= self.seconds:
            hits.popleft()

        return hits

    def _wait(self, hits: deque[float], now: float) -> int:
        if len(hits) < self.limit:
            return 0

        return max(1, math.ceil(self.seconds - (now - hits[0])))

    def _evict(self, now: float) -> None:
        if len(self._hits) <= self.max_keys:
            return

        idle = [
            key for key, hits in self._hits.items() if not hits or now - hits[-1] >= self.seconds
        ]

        for key in idle:
            del self._hits[key]

    def wait_for(self, key: str) -> int:
        # time (in s) until the key may act again (0 = allowed). Records nothing
        now = time.monotonic()

        with self._lock:
            return self._wait(self._current(key, now), now)

    def hit(self, key: str) -> None:
        now = time.monotonic()

        with self._lock:
            self._current(key, now).append(now)
            self._evict(now)

    def reserve(self, key: str) -> int:
        # atomically check and record one action (0 = allowed)
        now = time.monotonic()

        with self._lock:
            hits = self._current(key, now)
            wait = self._wait(hits, now)

            if not wait:
                hits.append(now)
                self._evict(now)

            return wait


def limit_per_client(limiter: KeyedLimiter, message: str) -> Callable[[Request], None]:
    def dependency(request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        wait = limiter.reserve(client)

        if wait:
            raise HTTPException(429, message, headers={"Retry-After": str(wait)})

    return dependency


# per-client caps; each uncached institution search spends third-party API quota
limit_institution_search = limit_per_client(
    KeyedLimiter(20, 60),
    "Too many institution searches. Wait a minute and try again.",
)
limit_login = limit_per_client(
    KeyedLimiter(20, 60),
    "Too many sign-in attempts. Wait a minute and try again.",
)
limit_signup = limit_per_client(
    KeyedLimiter(10, 3600),
    "Too many sign-up attempts. Try again later.",
)
limit_captcha = limit_per_client(
    KeyedLimiter(30, 60),
    "Too many CAPTCHA requests. Wait a minute and try again.",
)

# failed passwords per account: 10 per 15 minutes
LOGIN_FAILURES = KeyedLimiter(10, 900)

# per-student cap, so one account can't use up shared Studid budget
STUDID_START_LIMIT = KeyedLimiter(5, 600)
STUDID_CHECK_LIMIT = KeyedLimiter(30, 60)

# manual review requests and document uploads per student
MANUAL_LIMIT = KeyedLimiter(10, 3600)
