"""Task FHIR endpoints (CRUD, claim, complete)."""
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request

from app.models.fhir.task import Task, TaskUpdate, TaskResponse, Reference as TaskRef, TaskOutput
from app.services.store import get_task, list_tasks, update_task
from app.services.time_based_escalation import is_task_overdue

router = APIRouter(prefix="/fhir", tags=["fhir"])

ALLOWED_TRANSITIONS = {
    "requested": ["accepted"],
    "accepted": ["completed"],
}


def _task_to_response(task: Task) -> TaskResponse:
    """Enrich Task with computed overdue (not persisted)."""
    return TaskResponse(**(task.model_dump()), overdue=is_task_overdue(task))


@router.get("/Task", response_model=list[TaskResponse])
def list_tasks_api(
    owner: str | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[TaskResponse]:
    """List Tasks, optionally filtered by owner and status. Includes accepted_at, escalated_at, overdue."""
    tasks = list_tasks(owner_id=owner, status=status, limit=limit)
    return [_task_to_response(t) for t in tasks]


@router.get("/Task/{task_id}", response_model=TaskResponse)
def get_task_api(task_id: str) -> TaskResponse:
    """Get a Task by id. Includes accepted_at, escalated_at, overdue."""
    task = get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return _task_to_response(task)


@router.patch("/Task/{task_id}", response_model=TaskResponse)
def patch_task(task_id: str, body: TaskUpdate, request: Request) -> TaskResponse:
    """Update a Task (e.g. claim with status=accepted, or complete with status=completed and output)."""
    existing = get_task(task_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Task not found")
    current_status = getattr(existing, "status", None) or "requested"
    new_status = body.status
    if new_status is not None:
        allowed = ALLOWED_TRANSITIONS.get(current_status, [])
        if new_status not in allowed:
            raise HTTPException(status_code=400, detail="Invalid task state transition.")
    user_id = (request.headers.get("X-User-Id") or "").strip() or "unknown"
    update_dict = body.model_dump(exclude_none=True)
    now = datetime.utcnow()
    if "completed_at" not in update_dict and body.status == "completed":
        update_dict["completed_at"] = now
    if body.status == "accepted" and getattr(existing, "accepted_at", None) is None:
        update_dict["accepted_at"] = now
        update_dict["accepted_by"] = user_id
    if body.status == "completed":
        update_dict["completed_by"] = user_id
    updated = update_task(task_id, update_dict, user_id=user_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")
    return _task_to_response(updated)
