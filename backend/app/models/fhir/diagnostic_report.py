"""FHIR-aligned DiagnosticReport model (minimal subset)."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class Reference(BaseModel):
    """FHIR Reference."""
    reference: Optional[str] = None
    display: Optional[str] = None


class DiagnosticReportCreate(BaseModel):
    """Payload to create a DiagnosticReport."""
    subject: Optional[Reference] = None  # patient ref
    patient_id: Optional[str] = None
    patient_name: Optional[str] = None
    status: str = "final"
    code: Optional[dict] = None  # e.g. {"coding": [{"code": "RAD", "display": "Radiology"}]}
    conclusion: str = ""
    critical: bool = False
    ordering_physician_id: Optional[str] = None


class DiagnosticReport(BaseModel):
    """FHIR-aligned DiagnosticReport (R4 subset)."""
    resourceType: str = "DiagnosticReport"
    id: Optional[str] = None
    status: str = "final"
    code: Optional[dict] = None
    subject: Optional[Reference] = None
    conclusion: Optional[str] = None
    issued: Optional[datetime] = None
    critical: bool = False
    ordering_physician_id: Optional[str] = None

    class Config:
        from_attributes = True
