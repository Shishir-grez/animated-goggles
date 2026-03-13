import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Optional

from app.config.models import PoolConfig
from app.engine.context import TaskContext
from app.engine.evaluator import PriorityEngine
from app.engine.priority_tree import EvaluationResult
from app.executor.executor import TaskRecord
from app.executor.hierarchy import ExecutorRegistry


class ExecutorManager:
    def __init__(self, config: PoolConfig, max_workers: int = 50):
        self._config = config
        self._thread_pool = ThreadPoolExecutor(max_workers=max_workers)
        self._task_store: dict[str, TaskRecord] = {}
        self._store_lock = threading.Lock()
        self._registry = ExecutorRegistry(
            config.executors, self._thread_pool, self._task_store
        )
        self._engine = PriorityEngine(config)
        self._accepting = True

    def submit(
        self,
        context: TaskContext,
        callable_fn: Optional[Callable] = None,
    ) -> tuple[str, EvaluationResult]:
        if not self._accepting:
            raise RuntimeError("ExecutorManager is shutting down")

        result = self._engine.evaluate(context)

        executor = self._registry.get(result.executor_id)
        if executor is None:
            raise ValueError(f"Executor '{result.executor_id}' not found")

        task_id = context.task_id

        # Default no-op if no callable provided
        if callable_fn is None:
            callable_fn = lambda: time.sleep(0.001)

        # Create task record
        with self._store_lock:
            self._task_store[task_id] = TaskRecord(task_id=task_id)

        # Resolve sort value from context
        sort_field = result.sort_field
        sort_value = context.get(sort_field) or context.submitted_at

        status = executor.submit(
            task_id=task_id,
            callable_fn=callable_fn,
            path_vector=result.path_vector,
            sort_value=sort_value,
            sort_direction=result.sort_direction,
        )

        if status == "REJECTED":
            with self._store_lock:
                del self._task_store[task_id]
            raise OverflowError("Queue is full — task rejected (429)")

        with self._store_lock:
            if task_id in self._task_store:
                self._task_store[task_id].status = status

        return status, result

    def get_task(self, task_id: str) -> Optional[TaskRecord]:
        return self._task_store.get(task_id)

    def stats(self) -> dict:
        executor_stats = {
            eid: e.stats() for eid, e in self._registry.all().items()
        }
        total_submitted = sum(s["total_submitted"] for s in executor_stats.values())
        total_completed = sum(s["total_completed"] for s in executor_stats.values())
        total_failed = sum(s["total_failed"] for s in executor_stats.values())

        return {
            "executors": executor_stats,
            "overall": {
                "total_submitted": total_submitted,
                "total_completed": total_completed,
                "total_failed": total_failed,
                "active_threads": self._thread_pool._work_queue.qsize(),
            },
        }

    def reload_config(self, new_config: PoolConfig):
        self._engine.reload(new_config)
        # Update TPS limits on existing executors
        for spec in new_config.executors:
            executor = self._registry.get(spec.id)
            if executor:
                executor.tps_limit = spec.tps
                executor._tps_counter.tps_limit = spec.tps
                executor.queue_capacity = spec.queue_capacity
                executor._queue.capacity = spec.queue_capacity
        self._config = new_config

    def shutdown(self, timeout: float = 5.0):
        self._accepting = False
        self._registry.shutdown(timeout=timeout)
        self._thread_pool.shutdown(wait=True)
