import os
import pytest
import tempfile
import yaml
from pydantic import ValidationError
from app.config.loader import load_config
from app.config.models import PoolConfig


VALID_CONFIG = {
    "pool": {
        "name": "test-pool",
        "version": "1.0",
        "executors": [
            {"id": "main", "tps": 100, "queue_capacity": 500},
            {"id": "vip", "parent": "main", "tps": 50, "queue_capacity": 200},
        ],
        "priority-tree": [
            {
                "name": "VIP",
                "condition": 'customer_tier == "VIP"',
                "sort_by": {"field": "amount", "direction": "DESC"},
                "executor": "vip",
            },
            {
                "name": "DEFAULT",
                "condition": "true",
                "sort_by": {"field": "submitted_at", "direction": "ASC"},
                "executor": "main",
            },
        ],
    }
}


def test_valid_config_loads():
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False
    ) as f:
        yaml.dump(VALID_CONFIG, f)
        path = f.name

    try:
        config = load_config(path)
        assert config.name == "test-pool"
        assert config.version == "1.0"
        assert len(config.executors) == 2
        assert len(config.priority_tree) == 2
        assert config.priority_tree[0].name == "VIP"
    finally:
        os.unlink(path)


def test_invalid_config_missing_priority_tree():
    bad_config = {
        "name": "bad-pool",
        "version": "1.0",
        "executors": [{"id": "main", "tps": 100, "queue_capacity": 500}],
        "priority_tree": [],
    }
    with pytest.raises((ValidationError, ValueError)):
        PoolConfig(**bad_config)


def test_invalid_executor_reference():
    bad_config = {
        "name": "bad-pool",
        "version": "1.0",
        "executors": [{"id": "main", "tps": 100, "queue_capacity": 500}],
        "priority_tree": [
            {
                "name": "NODE",
                "condition": "true",
                "executor": "nonexistent",
            }
        ],
    }
    with pytest.raises((ValidationError, ValueError)):
        PoolConfig(**bad_config)


def test_invalid_parent_reference():
    bad_config = {
        "name": "bad-pool",
        "version": "1.0",
        "executors": [
            {"id": "child", "parent": "nonexistent", "tps": 50, "queue_capacity": 200}
        ],
        "priority_tree": [
            {"name": "DEFAULT", "condition": "true", "executor": "child"}
        ],
    }
    with pytest.raises((ValidationError, ValueError)):
        PoolConfig(**bad_config)
