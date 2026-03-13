import logging
from dataclasses import dataclass, field
from typing import Optional
from app.config.models import PriorityNode
from app.engine.condition import evaluate_condition
from app.engine.context import TaskContext

logger = logging.getLogger(__name__)


@dataclass
class EvaluationResult:
    path_vector: list[int]
    executor_id: str
    sort_field: str
    sort_direction: str
    matched_path: str


def _walk_nodes(
    nodes: list[PriorityNode],
    context: TaskContext,
    path_vector: list[int],
    path_names: list[str],
    depth: int = 0,
) -> Optional[EvaluationResult]:
    for idx, node in enumerate(nodes, start=1):
        if evaluate_condition(node.condition, context):
            current_vector = path_vector + [idx]
            current_names = path_names + [node.name]

            # If there are nested levels, try to descend
            if node.nested_levels:
                nested_result = _walk_nodes(
                    node.nested_levels,
                    context,
                    current_vector,
                    current_names,
                    depth + 1,
                )
                if nested_result:
                    return nested_result
                # No nested match — parent node is the match (needs executor)

            # This node is the final match
            executor_id = node.executor
            if not executor_id:
                logger.warning(
                    "Matched node '%s' has no executor configured", node.name
                )
                continue

            sort_field = node.sort_by.field if node.sort_by else "submitted_at"
            sort_direction = node.sort_by.direction if node.sort_by else "ASC"

            return EvaluationResult(
                path_vector=current_vector,
                executor_id=executor_id,
                sort_field=sort_field,
                sort_direction=sort_direction,
                matched_path=" → ".join(current_names),
            )

    return None


def walk_priority_tree(
    nodes: list[PriorityNode], context: TaskContext
) -> EvaluationResult:
    result = _walk_nodes(nodes, context, [], [])

    if result is None:
        logger.warning(
            "No priority tree node matched for task %s — using fallback", context.task_id
        )
        result = EvaluationResult(
            path_vector=[999],
            executor_id=nodes[0].executor or "default" if nodes else "default",
            sort_field="submitted_at",
            sort_direction="ASC",
            matched_path="FALLBACK",
        )

    return result
