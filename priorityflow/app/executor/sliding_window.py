import time
import threading
from collections import deque


class SlidingWindowCounter:
    def __init__(self, tps_limit: int):
        self.tps_limit = tps_limit
        self._window: deque[float] = deque()
        self._lock = threading.Lock()

    def _clean_expired(self):
        now = time.monotonic()
        cutoff = now - 1.0
        while self._window and self._window[0] < cutoff:
            self._window.popleft()

    def allow(self) -> bool:
        with self._lock:
            self._clean_expired()
            if len(self._window) < self.tps_limit:
                self._window.append(time.monotonic())
                return True
            return False

    def record(self):
        with self._lock:
            self._window.append(time.monotonic())

    def current_tps(self) -> int:
        with self._lock:
            self._clean_expired()
            return len(self._window)
