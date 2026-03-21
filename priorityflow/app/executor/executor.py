import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from app.executor.sliding_window import SlidingWindowCounter
from app.executor.priority_queue import PriorityQueue

logger = logging.getLogger(__name__)


@dataclass
class TaskRecord:
    task_id: str
    status: str = "SUBMITTED"
    submitted_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    error: Optional[str] = None


class Executor:
    def __init__(
        self,
        executor_id: str,
        tps_limit: int,
        queue_capacity: int,
        thread_pool: ThreadPoolExecutor,
        task_store: dict,
        parent: Optional["Executor"] = None,
    ):
        self.id = executor_id
        self.tps_limit = tps_limit
        self.queue_capacity = queue_capacity
        self._thread_pool = thread_pool
        self._task_store = task_store
        self.parent = parent

        self._tps_counter = SlidingWindowCounter(tps_limit)
        self._queue = PriorityQueue(queue_capacity)

        # Stats
        self._submitted = 0
        self._queued = 0
        self._executed = 0
        self._rejected = 0
        self._failed = 0
        self._stats_lock = threading.Lock()

        # Drainer
        self._shutdown = threading.Event()
        self._drainer = threading.Thread(target=self._drain_loop, daemon=True)
        self._drainer.start()

    def submit(
        self,
        task_id: str,
        callable_fn: Callable,
        path_vector: list[int],
        sort_value: Any,
        sort_direction: str,
    ) -> str:
        with self._stats_lock:
            self._submitted += 1

        task_data = {
            "task_id": task_id,
            "callable": callable_fn,
            "path_vector": path_vector,
            "sort_value": sort_value,
            "sort_direction": sort_direction,
        }

        # Check own TPS and parent TPS
        if self._tps_counter.allow() and (
            self.parent is None or self.parent._tps_counter.allow()
        ):
            self._execute(task_id, callable_fn)
            return "RUNNING"
        else:
            queued = self._queue.push(path_vector, sort_value, sort_direction, task_data)
            if queued:
                self._update_task_status(task_id, "QUEUED")
                with self._stats_lock:
                    self._queued += 1
                return "QUEUED"
            else:
                with self._stats_lock:
                    self._rejected += 1
                return "REJECTED"

    def _execute(self, task_id: str, callable_fn: Callable):
        self._update_task_status(task_id, "RUNNING")
        future = self._thread_pool.submit(self._run_task, task_id, callable_fn)

    def _run_task(self, task_id: str, callable_fn: Callable):
        record = self._task_store.get(task_id)
        if record:
            record.started_at = time.time()
        try:
            callable_fn()
            self._update_task_status(task_id, "COMPLETED")
            with self._stats_lock:
                self._executed += 1
        except Exception as e:
            logger.exception("Task %s failed: %s", task_id, e)
            record = self._task_store.get(task_id)
            if record:
                record.error = str(e)
            self._update_task_status(task_id, "FAILED")
            with self._stats_lock:
                self._failed += 1

    def _update_task_status(self, task_id: str, status: str):
        record = self._task_store.get(task_id)
        if record:
            record.status = status
            if status == "COMPLETED" or status == "FAILED":
                record.completed_at = time.time()
            elif status == "RUNNING":
                record.started_at = time.time()

    def _drain_loop(self):
        while not self._shutdown.is_set():
            if not self._queue.is_empty():
                if self._tps_counter.allow() and (
                    self.parent is None or self.parent._tps_counter.allow()
                ):
                    task_data = self._queue.pop()
                    if task_data:
                        task_id = task_data["task_id"]
                        callable_fn = task_data["callable"]
                        self._execute(task_id, callable_fn)
            time.sleep(0.01)

    def shutdown(self, timeout: float = 5.0):
        self._shutdown.set()
        self._drainer.join(timeout=timeout)

    def stats(self) -> dict:
        with self._stats_lock:
            return {
                "current_tps": self._tps_counter.current_tps(),
                "tps_limit": self.tps_limit,
                "queue_depth": self._queue.size(),
                "total_submitted": self._submitted,
                "total_completed": self._executed,
                "total_failed": self._failed,
                "total_rejected": self._rejected,
            }
