import json
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.api.schemas import (
    TaskSubmitRequest,
    TaskSubmitResponse,
    TaskStatusResponse,
    StatsResponse,
    ConfigReloadResponse,
)
from app.db.database import get_db
from app.db.models import TaskHistory
from app.engine.context import TaskContext
from app.config.loader import load_config

logger = logging.getLogger(__name__)
router = APIRouter()


def _ts(epoch_ms: int) -> str:
    return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc).isoformat()


@router.post("/tasks", response_model=TaskSubmitResponse, status_code=200)
async def submit_task(
    request_body: TaskSubmitRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    manager = request.app.state.manager

    context = TaskContext(
        payload=request_body.payload,
        metadata=request_body.metadata,
    )

    try:
        status, result = manager.submit(context)
    except OverflowError:
        raise HTTPException(status_code=429, detail="Queue is full. Try again later.")
    except Exception as e:
        logger.exception("Failed to submit task: %s", e)
        raise HTTPException(status_code=400, detail=str(e))

    # Persist to DB (best-effort)
    try:
        sort_value = context.get(result.sort_field)
        record = TaskHistory(
            task_id=context.task_id,
            payload=request_body.payload,
            metadata_=request_body.metadata,
            priority_path=result.matched_path,
            path_vector=json.dumps(result.path_vector),
            executor_id=result.executor_id,
            sort_value=str(sort_value) if sort_value is not None else None,
            status=status,
            submitted_at=datetime.fromtimestamp(
                context.submitted_at / 1000, tz=timezone.utc
            ).replace(tzinfo=None),
        )
        db.add(record)
        await db.commit()
    except Exception as e:
        logger.warning("DB persist failed (non-fatal): %s", e)

    return TaskSubmitResponse(
        task_id=context.task_id,
        status=status,
        priority_path=result.matched_path,
        path_vector=result.path_vector,
        executor=result.executor_id,
        submitted_at=_ts(context.submitted_at),
    )


@router.get("/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    manager = request.app.state.manager

    # Try in-memory first
    record = manager.get_task(task_id)
    if record:
        return TaskStatusResponse(
            task_id=record.task_id,
            status=record.status,
            submitted_at=datetime.fromtimestamp(record.submitted_at, tz=timezone.utc).isoformat() if record.submitted_at else None,
            started_at=datetime.fromtimestamp(record.started_at, tz=timezone.utc).isoformat() if record.started_at else None,
            completed_at=datetime.fromtimestamp(record.completed_at, tz=timezone.utc).isoformat() if record.completed_at else None,
            error=record.error,
        )

    # DB fallback
    try:
        result = await db.execute(
            select(TaskHistory).where(TaskHistory.task_id == task_id)
        )
        db_record = result.scalar_one_or_none()
        if db_record:
            return TaskStatusResponse(
                task_id=db_record.task_id,
                status=db_record.status,
                priority_path=db_record.priority_path,
                executor=db_record.executor_id,
                submitted_at=db_record.submitted_at.isoformat() if db_record.submitted_at else None,
                started_at=db_record.started_at.isoformat() if db_record.started_at else None,
                completed_at=db_record.completed_at.isoformat() if db_record.completed_at else None,
                error=db_record.error_message,
            )
    except Exception as e:
        logger.warning("DB query failed: %s", e)

    raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")


@router.get("/stats", response_model=StatsResponse)
async def get_stats(request: Request):
    manager = request.app.state.manager
    raw = manager.stats()
    return StatsResponse(**raw)


@router.put("/config/reload", response_model=ConfigReloadResponse)
async def reload_config(request: Request):
    manager = request.app.state.manager
    try:
        new_config = load_config()
        manager.reload_config(new_config)
        return ConfigReloadResponse(status="reloaded", version=new_config.version)
    except Exception as e:
        return ConfigReloadResponse(status="failed", errors=[str(e)])
