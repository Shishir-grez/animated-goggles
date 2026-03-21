import heapq
import threading
from typing import Any, Optional


class PriorityQueue:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self._heap: list = []
        self._counter = 0
        self._lock = threading.Lock()

    def push(self, path_vector: list[int], sort_value: Any, sort_direction: str, task_data: Any) -> bool:
        with self._lock:
            if len(self._heap) >= self.capacity:
                return False

            # For DESC: negate numeric sort_value so heap ordering inverts
            if sort_direction == "DESC" and isinstance(sort_value, (int, float)):
                heap_sort_value = -sort_value
            else:
                heap_sort_value = sort_value if sort_value is not None else 0

            entry = (path_vector, heap_sort_value, self._counter, task_data)
            heapq.heappush(self._heap, entry)
            self._counter += 1
            return True

    def pop(self) -> Optional[Any]:
        with self._lock:
            if not self._heap:
                return None
            _, _, _, task_data = heapq.heappop(self._heap)
            return task_data

    def size(self) -> int:
        with self._lock:
            return len(self._heap)

    def is_empty(self) -> bool:
        with self._lock:
            return len(self._heap) == 0
