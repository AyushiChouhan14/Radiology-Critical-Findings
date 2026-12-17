"""FHIR-aligned Task model (minimal subset for escalation)."""
from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field


class Reference(BaseModel):
    """FHIR Reference."""
    reference: Optional[str] = None
    display: Optional[str] = None


class TaskOutput(BaseModel):
    """Task output (e.g. acknowledgment note)."""
    type: Optional[dict] = None  # e.g. {"coding": [{"code": "ack"}]}
    valueString: Optional[str] = None


class TaskCreate(BaseModel):
    """Payload to create a Task (escalation)."""
    focus: Optional[Reference] = None  # DiagnosticReport ref
    for_ref: Optional[Reference] = None  # physician (FHIR "for")
    owner: Optional[Reference] = None
    description: Optional[str] = None
    intent: str = "order"
    status: str = "requested"


class TaskUpdate(BaseModel):
    """Payload to update a Task (claim, complete)."""
    status: Optional[str] = None  # accepted | completed | escalated (set by backend only)
    owner: Optional[Reference] = None
    output: Optional[List[TaskOutput]] = None  # e.g. acknowledgment note
    completed_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    escalated_at: Optional[datetime] = None


class Task(BaseModel):
    """FHIR-aligned Task (R4 subset)."""
    resourceType: str = "Task"
    id: Optional[str] = None
    intent: str = "order"
    status: str = "requested"  # requested | accepted | completed | escalated
    description: Optional[str] = None
    focus: Optional[Reference] = None
    for_ref: Optional[Reference] = None  # "for" in FHIR
    owner: Optional[Reference] = None
    output: Optional[List[TaskOutput]] = None
    authoredOn: Optional[datetime] = None
    lastModified: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    escalated_at: Optional[datetime] = None
    accepted_by: Optional[str] = None
    completed_by: Optional[str] = None
    escalated_by: Optional[str] = None
    escalation_level: int = 0

    class Config:
        from_attributes = True


class TaskResponse(Task):
    """Task plus computed overdue flag (not persisted)."""
    overdue: bool = False
