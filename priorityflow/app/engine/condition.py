import re
from typing import Any
from app.engine.context import TaskContext

OPERATORS = [">=", "<=", "!=", "==", ">", "<"]


def _resolve_value(raw: str) -> Any:
    raw = raw.strip()
    # String literal
    if (raw.startswith('"') and raw.endswith('"')) or (
        raw.startswith("'") and raw.endswith("'")
    ):
        return raw[1:-1]
    # Boolean
    if raw.lower() == "true":
        return True
    if raw.lower() == "false":
        return False
    # Number
    try:
        if "." in raw:
            return float(raw)
        return int(raw)
    except ValueError:
        return raw


def _compare(field_value: Any, operator: str, literal_value: Any) -> bool:
    # Type coercion: if field is string and literal is number, try conversion
    if isinstance(field_value, str) and isinstance(literal_value, (int, float)):
        try:
            field_value = float(field_value)
        except (ValueError, TypeError):
            pass

    if field_value is None:
        return False

    if operator == "==":
        return field_value == literal_value
    elif operator == "!=":
        return field_value != literal_value
    elif operator == ">":
        return field_value > literal_value
    elif operator == "<":
        return field_value < literal_value
    elif operator == ">=":
        return field_value >= literal_value
    elif operator == "<=":
        return field_value <= literal_value
    return False


def _eval_single(condition: str, context: TaskContext) -> bool:
    condition = condition.strip()
    if condition.lower() == "true":
        return True

    for op in OPERATORS:
        if op in condition:
            parts = condition.split(op, 1)
            if len(parts) == 2:
                field_name = parts[0].strip()
                raw_value = parts[1].strip()
                field_value = context.get(field_name)
                literal_value = _resolve_value(raw_value)
                return _compare(field_value, op, literal_value)

    return False


def evaluate_condition(condition: str, context: TaskContext) -> bool:
    # Check for AND (case-insensitive word boundary)
    and_match = re.split(r"\bAND\b", condition, flags=re.IGNORECASE)
    if len(and_match) > 1:
        return all(_eval_single(part, context) for part in and_match)

    # Check for OR
    or_match = re.split(r"\bOR\b", condition, flags=re.IGNORECASE)
    if len(or_match) > 1:
        return any(_eval_single(part, context) for part in or_match)

    return _eval_single(condition, context)
