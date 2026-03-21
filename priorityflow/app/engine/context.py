import uuid
import time
from typing import Any, Optional


class TaskContext:
    def __init__(self, payload: dict, metadata: Optional[dict] = None):
        self._data: dict[str, Any] = {}

        # Flatten payload into dot-notation keys
        self._flatten(payload, prefix="")

        # Inject system fields
        self._data["sys.task_id"] = str(uuid.uuid4())
        self._data["sys.submitted_at"] = int(time.time() * 1000)

        # Merge metadata with ctx. prefix
        if metadata:
            for k, v in metadata.items():
                self._data[f"ctx.{k}"] = v

    def _flatten(self, obj: Any, prefix: str):
        if isinstance(obj, dict):
            for key, value in obj.items():
                new_key = f"{prefix}.{key}" if prefix else key
                if isinstance(value, dict):
                    self._flatten(value, new_key)
                else:
                    self._data[new_key] = value
        else:
            self._data[prefix] = obj

    def get(self, key: str) -> Any:
        return self._data.get(key)

    @property
    def task_id(self) -> str:
        return self._data["sys.task_id"]

    @property
    def submitted_at(self) -> int:
        return self._data["sys.submitted_at"]

    @property
    def all_fields(self) -> dict:
        return dict(self._data)
