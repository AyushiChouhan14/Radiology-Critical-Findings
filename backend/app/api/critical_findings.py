"""Custom endpoint: trigger escalation for a critical finding."""
from fastapi import APIRouter, HTTPException

from app.models.custom import CriticalFindingRequest, CriticalFindingResponse
from app.services.store import get_report
from app.services.escalation import escalate_critical_finding

router = APIRouter(prefix="/custom", tags=["custom"])


@router.post("/critical-findings", response_model=CriticalFindingResponse)
def post_critical_finding(body: CriticalFindingRequest) -> CriticalFindingResponse:
    """Accept a critical finding and create Task + Communication (escalation)."""
    report = get_report(body.report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    try:
        task_id, comm_id = escalate_critical_finding(
            report_id=body.report_id,
            ordering_physician_id=body.ordering_physician_id,
            message=body.message,
        )
    except ValueError as e:
        if "Active escalation already exists" in str(e):
            raise HTTPException(status_code=409, detail="Active escalation already exists for this report.")
        raise HTTPException(status_code=404, detail=str(e))
    return CriticalFindingResponse(
        task_id=task_id,
        communication_id=comm_id,
        message="Escalation created successfully.",
    )
