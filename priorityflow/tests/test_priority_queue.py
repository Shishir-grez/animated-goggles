import pytest
from app.executor.priority_queue import PriorityQueue


def test_priority_ordering():
    q = PriorityQueue(capacity=10)
    # Lower path vector = higher priority
    q.push([3], 0, "ASC", {"task": "low-priority"})
    q.push([1], 0, "ASC", {"task": "high-priority"})
    q.push([2], 0, "ASC", {"task": "mid-priority"})

    assert q.pop()["task"] == "high-priority"
    assert q.pop()["task"] == "mid-priority"
    assert q.pop()["task"] == "low-priority"


def test_queue_rejects_when_full():
    q = PriorityQueue(capacity=2)
    assert q.push([1], 0, "ASC", {"task": "a"}) is True
    assert q.push([2], 0, "ASC", {"task": "b"}) is True
    assert q.push([3], 0, "ASC", {"task": "c"}) is False  # Rejected


def test_desc_sort_ordering():
    q = PriorityQueue(capacity=10)
    # Same path vector, sort by amount DESC (higher amount = higher priority)
    q.push([1], 100, "DESC", {"task": "low-amount"})
    q.push([1], 500, "DESC", {"task": "high-amount"})
    q.push([1], 300, "DESC", {"task": "mid-amount"})

    assert q.pop()["task"] == "high-amount"
    assert q.pop()["task"] == "mid-amount"
    assert q.pop()["task"] == "low-amount"


def test_size_and_is_empty():
    q = PriorityQueue(capacity=10)
    assert q.is_empty() is True
    q.push([1], 0, "ASC", {"task": "x"})
    assert q.size() == 1
    assert q.is_empty() is False
    q.pop()
    assert q.is_empty() is True
