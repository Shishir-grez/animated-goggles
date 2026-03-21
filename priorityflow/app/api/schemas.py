from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel


class TaskSubmitRequest(BaseModel):
    payload: dict[str, Any]
    metadata: Optional[dict[str, Any]] = None


class TaskSubmitResponse(BaseModel):
    task_id: str
    status: str
    priority_path: str
    path_vector: list[int]
    executor: str
    submitted_at: str


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    priority_path: Optional[str] = None
    executor: Optional[str] = None
    submitted_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None


class ExecutorStats(BaseModel):
    current_tps: int
    tps_limit: int
    queue_depth: int
    total_submitted: int
    total_completed: int
    total_failed: int
    total_rejected: int


class OverallStats(BaseModel):
    total_submitted: int
    total_completed: int
    total_failed: int
    active_threads: int


class StatsResponse(BaseModel):
    executors: dict[str, ExecutorStats]
    overall: OverallStats


class ConfigReloadResponse(BaseModel):
    status: str
    version: Optional[str] = None
    errors: Optional[list[str]] = None
