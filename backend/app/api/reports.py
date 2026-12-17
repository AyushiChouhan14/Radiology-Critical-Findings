"""DiagnosticReport FHIR and related endpoints."""
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends

from app.auth import get_optional_user_id
from app.models.fhir.diagnostic_report import DiagnosticReport, DiagnosticReportCreate, Reference
from app.services.store import save_report, get_report, list_reports
from app.services.escalation import escalate_critical_finding
from app.models.custom import CriticalFindingRequest, CriticalFindingResponse

router = APIRouter(prefix="/fhir", tags=["fhir"])


@router.post("/DiagnosticReport", response_model=DiagnosticReport)
def create_diagnostic_report(
    payload: DiagnosticReportCreate,
    user_id: Optional[str] = Depends(get_optional_user_id),
) -> DiagnosticReport:
    """Create a DiagnosticReport. If critical=True, escalation is auto-triggered (Task + Communication)."""
    ref = None
    if payload.patient_id or payload.patient_name:
        ref = Reference(
            reference=f"Patient/{payload.patient_id}" if payload.patient_id else None,
            display=payload.patient_name,
        )
    report = DiagnosticReport(
        status=payload.status,
        code=payload.code,
        subject=ref,
        conclusion=payload.conclusion,
        critical=payload.critical,
        ordering_physician_id=payload.ordering_physician_id,
    )
    saved = save_report(report, user_id=user_id)
    if payload.critical:
        try:
            escalate_critical_finding(
                report_id=saved.id,
                ordering_physician_id=payload.ordering_physician_id,
                message=None,
            )
        except ValueError as e:
            if "Active escalation already exists" in str(e):
                raise HTTPException(status_code=409, detail="Active escalation already exists for this report.")
            raise
    return saved


@router.get("/DiagnosticReport", response_model=list[DiagnosticReport])
def list_diagnostic_reports(limit: int = 100) -> list[DiagnosticReport]:
    """List DiagnosticReports."""
    return list_reports(limit=limit)


@router.get("/DiagnosticReport/{report_id}", response_model=DiagnosticReport)
def get_diagnostic_report(report_id: str) -> DiagnosticReport:
    """Get a DiagnosticReport by id."""
    report = get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report
