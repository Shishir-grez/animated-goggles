from app.config.models import PoolConfig
from app.engine.context import TaskContext
from app.engine.priority_tree import EvaluationResult, walk_priority_tree


class PriorityEngine:
    def __init__(self, config: PoolConfig):
        self.config = config

    def evaluate(self, context: TaskContext) -> EvaluationResult:
        return walk_priority_tree(self.config.priority_tree, context)

    def reload(self, new_config: PoolConfig):
        self.config = new_config
