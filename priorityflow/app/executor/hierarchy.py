from concurrent.futures import ThreadPoolExecutor
from app.config.models import ExecutorSpec
from app.executor.executor import Executor


class ExecutorRegistry:
    def __init__(
        self,
        executor_specs: list[ExecutorSpec],
        thread_pool: ThreadPoolExecutor,
        task_store: dict,
    ):
        self._executors: dict[str, Executor] = {}
        self._thread_pool = thread_pool
        self._task_store = task_store
        self._build(executor_specs)

    def _build(self, specs: list[ExecutorSpec]):
        # Create executors without parents first
        for spec in specs:
            if spec.parent is None:
                self._executors[spec.id] = Executor(
                    executor_id=spec.id,
                    tps_limit=spec.tps,
                    queue_capacity=spec.queue_capacity,
                    thread_pool=self._thread_pool,
                    task_store=self._task_store,
                    parent=None,
                )

        # Create child executors (up to 2 passes for grandchildren)
        for _ in range(3):
            for spec in specs:
                if spec.parent and spec.id not in self._executors:
                    parent = self._executors.get(spec.parent)
                    if parent:
                        self._executors[spec.id] = Executor(
                            executor_id=spec.id,
                            tps_limit=spec.tps,
                            queue_capacity=spec.queue_capacity,
                            thread_pool=self._thread_pool,
                            task_store=self._task_store,
                            parent=parent,
                        )

    def get(self, executor_id: str) -> Executor:
        return self._executors.get(executor_id)

    def all(self) -> dict[str, Executor]:
        return self._executors

    def shutdown(self, timeout: float = 5.0):
        for executor in self._executors.values():
            executor.shutdown(timeout=timeout)
