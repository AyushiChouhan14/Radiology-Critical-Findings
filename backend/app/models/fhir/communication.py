"""FHIR-aligned Communication model (minimal subset)."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class Reference(BaseModel):
    """FHIR Reference."""
    reference: Optional[str] = None
    display: Optional[str] = None


class CommunicationPayload(BaseModel):
    """Communication content."""
    contentString: Optional[str] = None


class CommunicationCreate(BaseModel):
    """Payload to create a Communication (notification record)."""
    status: str = "completed"
    payload: List[CommunicationPayload]
    recipient: Optional[List[Reference]] = None
    sent: Optional[datetime] = None
    about: Optional[List[Reference]] = None  # e.g. DiagnosticReport


class Communication(BaseModel):
    """FHIR-aligned Communication (R4 subset)."""
    resourceType: str = "Communication"
    id: Optional[str] = None
    status: str = "completed"
    payload: Optional[List[CommunicationPayload]] = None
    recipient: Optional[List[Reference]] = None
    sent: Optional[datetime] = None
    about: Optional[List[Reference]] = None
    delivery_status: Optional[str] = None  # Phase 2: pending | sent | failed (from DB)

    class Config:
        from_attributes = True
