import pytest
from app.config.models import PriorityNode, SortSpec
from app.engine.context import TaskContext
from app.engine.priority_tree import walk_priority_tree


def make_tree():
    return [
        PriorityNode(
            name="PLATINUM_CUSTOMERS",
            condition='customer_tier == "PLATINUM"',
            sort_by=SortSpec(field="priority", direction="DESC"),
            executor="vip",
        ),
        PriorityNode(
            name="HIGH_VALUE",
            condition="amount > 100000",
            sort_by=SortSpec(field="amount", direction="DESC"),
            executor="vip",
        ),
        PriorityNode(
            name="DEFAULT",
            condition="true",
            sort_by=SortSpec(field="submitted_at", direction="ASC"),
            executor="bulk",
        ),
    ]


def test_first_match_wins():
    tree = make_tree()
    # Both PLATINUM and HIGH_VALUE match — should pick PLATINUM (index 1)
    ctx = TaskContext(payload={"customer_tier": "PLATINUM", "amount": 200000})
    result = walk_priority_tree(tree, ctx)
    assert result.matched_path == "PLATINUM_CUSTOMERS"
    assert result.path_vector == [1]
    assert result.executor_id == "vip"


def test_second_node_matches():
    tree = make_tree()
    ctx = TaskContext(payload={"customer_tier": "GOLD", "amount": 200000})
    result = walk_priority_tree(tree, ctx)
    assert result.matched_path == "HIGH_VALUE"
    assert result.path_vector == [2]
    assert result.executor_id == "vip"


def test_default_fallback():
    tree = make_tree()
    ctx = TaskContext(payload={"customer_tier": "BRONZE", "amount": 50})
    result = walk_priority_tree(tree, ctx)
    assert result.matched_path == "DEFAULT"
    assert result.path_vector == [3]
    assert result.executor_id == "bulk"


def test_nested_levels_path_vector():
    tree = [
        PriorityNode(
            name="TIER1",
            condition="true",
            executor=None,
            nested_levels=[
                PriorityNode(
                    name="TIER1_SUB1",
                    condition="amount > 1000",
                    executor="vip",
                    sort_by=SortSpec(field="amount", direction="DESC"),
                ),
                PriorityNode(
                    name="TIER1_SUB2",
                    condition="true",
                    executor="bulk",
                    sort_by=SortSpec(field="submitted_at", direction="ASC"),
                ),
            ],
        )
    ]
    ctx = TaskContext(payload={"amount": 5000})
    result = walk_priority_tree(tree, ctx)
    assert result.path_vector == [1, 1]
    assert result.matched_path == "TIER1 → TIER1_SUB1"
    assert result.executor_id == "vip"
