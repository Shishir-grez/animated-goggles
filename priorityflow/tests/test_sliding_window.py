import time
import pytest
from app.executor.sliding_window import SlidingWindowCounter


def test_tps_limit_enforced():
    counter = SlidingWindowCounter(tps_limit=5)
    results = [counter.allow() for _ in range(7)]
    allowed = results.count(True)
    denied = results.count(False)
    assert allowed == 5
    assert denied == 2


def test_window_resets_after_one_second():
    counter = SlidingWindowCounter(tps_limit=3)
    # Fill up the window
    for _ in range(3):
        assert counter.allow() is True
    # Now it's full
    assert counter.allow() is False

    # Wait for window to expire
    time.sleep(1.05)

    # Should allow again
    assert counter.allow() is True


def test_current_tps():
    counter = SlidingWindowCounter(tps_limit=10)
    counter.allow()
    counter.allow()
    counter.allow()
    assert counter.current_tps() == 3
