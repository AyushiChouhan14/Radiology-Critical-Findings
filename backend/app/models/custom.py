"""Custom models for critical findings and escalation."""
from typing import Optional
from pydantic import BaseModel


class CriticalFindingRequest(BaseModel):
    """Request to escalate a critical finding (creates Task + optional Communication)."""
    report_id: str
    severity: str = "critical"
    ordering_physician_id: Optional[str] = None
    message: Optional[str] = None


class CriticalFindingResponse(BaseModel):
    """Response after creating escalation."""
    task_id: str
    communication_id: Optional[str] = None
    message: str = "Escalation created successfully."
