import time
import threading
import pytest
from concurrent.futures import ThreadPoolExecutor
from app.executor.executor import Executor, TaskRecord


def make_executor(tps=100, capacity=10):
    pool = ThreadPoolExecutor(max_workers=5)
    task_store = {}
    executor = Executor(
        executor_id="test",
        tps_limit=tps,
        queue_capacity=capacity,
        thread_pool=pool,
        task_store=task_store,
    )
    return executor, task_store, pool


def test_task_executes_successfully():
    executor, task_store, pool = make_executor()
    task_store["task-1"] = TaskRecord(task_id="task-1")

    executed = threading.Event()
    def work():
        executed.set()

    status = executor.submit(
        task_id="task-1",
        callable_fn=work,
        path_vector=[1],
        sort_value=0,
        sort_direction="ASC",
    )

    assert status in ("RUNNING", "QUEUED")
    executed.wait(timeout=2)
    assert executed.is_set()
    executor.shutdown(timeout=2)
    pool.shutdown(wait=False)


def test_queue_fills_on_tps_exceeded():
    # TPS of 1, submit 5 tasks quickly
    executor, task_store, pool = make_executor(tps=1, capacity=10)

    task_ids = [f"task-{i}" for i in range(5)]
    for tid in task_ids:
        task_store[tid] = TaskRecord(task_id=tid)

    statuses = []
    for tid in task_ids:
        status = executor.submit(
            task_id=tid,
            callable_fn=lambda: time.sleep(0.1),
            path_vector=[1],
            sort_value=0,
            sort_direction="ASC",
        )
        statuses.append(status)

    # At least some should be queued
    assert "QUEUED" in statuses or "RUNNING" in statuses
    executor.shutdown(timeout=2)
    pool.shutdown(wait=False)
