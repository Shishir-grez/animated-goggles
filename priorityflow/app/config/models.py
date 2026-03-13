from typing import Optional
from pydantic import BaseModel, model_validator


class SortSpec(BaseModel):
    field: str
    direction: str = "ASC"

    @model_validator(mode="after")
    def validate_direction(self):
        if self.direction not in ("ASC", "DESC"):
            raise ValueError("direction must be ASC or DESC")
        return self


class PriorityNode(BaseModel):
    name: str
    condition: str
    sort_by: Optional[SortSpec] = None
    executor: Optional[str] = None
    nested_levels: Optional[list["PriorityNode"]] = None


PriorityNode.model_rebuild()


class ExecutorSpec(BaseModel):
    id: str
    parent: Optional[str] = None
    tps: int
    queue_capacity: int


class PoolConfig(BaseModel):
    name: str
    version: str
    executors: list[ExecutorSpec]
    priority_tree: list[PriorityNode]

    @model_validator(mode="after")
    def validate_tree_not_empty(self):
        if not self.priority_tree:
            raise ValueError("priority-tree must not be empty")
        return self

    @model_validator(mode="after")
    def validate_executor_references(self):
        executor_ids = {e.id for e in self.executors}

        def check_nodes(nodes: list[PriorityNode]):
            for node in nodes:
                if node.executor and node.executor not in executor_ids:
                    raise ValueError(
                        f"Node '{node.name}' references unknown executor '{node.executor}'"
                    )
                if node.nested_levels:
                    check_nodes(node.nested_levels)

        check_nodes(self.priority_tree)
        return self

    @model_validator(mode="after")
    def validate_no_circular_parents(self):
        parent_map = {e.id: e.parent for e in self.executors if e.parent}

        for executor_id in parent_map:
            visited = set()
            current = executor_id
            while current in parent_map:
                if current in visited:
                    raise ValueError(
                        f"Circular parent chain detected involving executor '{executor_id}'"
                    )
                visited.add(current)
                current = parent_map[current]

        return self

    @model_validator(mode="after")
    def validate_parent_exists(self):
        executor_ids = {e.id for e in self.executors}
        for e in self.executors:
            if e.parent and e.parent not in executor_ids:
                raise ValueError(
                    f"Executor '{e.id}' references unknown parent '{e.parent}'"
                )
        return self
