import pytest
from app.engine.context import TaskContext
from app.engine.condition import evaluate_condition


def make_context(payload: dict) -> TaskContext:
    return TaskContext(payload=payload)


def test_equality_operator():
    ctx = make_context({"customer_tier": "PLATINUM"})
    assert evaluate_condition('customer_tier == "PLATINUM"', ctx) is True
    assert evaluate_condition('customer_tier == "GOLD"', ctx) is False


def test_not_equal_and_greater_less_operators():
    ctx = make_context({"amount": 150000})
    assert evaluate_condition("amount != 0", ctx) is True
    assert evaluate_condition("amount > 100000", ctx) is True
    assert evaluate_condition("amount < 100000", ctx) is False
    assert evaluate_condition("amount >= 150000", ctx) is True
    assert evaluate_condition("amount <= 100000", ctx) is False


def test_and_combinator():
    ctx = make_context({"customer_tier": "PLATINUM", "amount": 200000})
    assert evaluate_condition('customer_tier == "PLATINUM" AND amount > 100000', ctx) is True
    assert evaluate_condition('customer_tier == "PLATINUM" AND amount > 500000', ctx) is False


def test_or_combinator():
    ctx = make_context({"customer_tier": "GOLD", "amount": 200000})
    assert evaluate_condition('customer_tier == "PLATINUM" OR amount > 100000', ctx) is True
    assert evaluate_condition('customer_tier == "BRONZE" OR amount > 1000000', ctx) is False


def test_true_catchall():
    ctx = make_context({})
    assert evaluate_condition("true", ctx) is True
    assert evaluate_condition("True", ctx) is True


def test_missing_field_returns_false():
    ctx = make_context({})
    assert evaluate_condition("nonexistent_field > 100", ctx) is False
