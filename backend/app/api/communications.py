"""Communication FHIR endpoints (list for notifications)."""
from fastapi import APIRouter, HTTPException

from app.models.fhir.communication import Communication
from app.services.store import get_communication, list_communications

router = APIRouter(prefix="/fhir", tags=["fhir"])


@router.get("/Communication", response_model=list[Communication])
def list_communications_api(limit: int = 100) -> list[Communication]:
    """List Communications (notification records)."""
    return list_communications(limit=limit)


@router.get("/Communication/{comm_id}", response_model=Communication)
def get_communication_api(comm_id: str) -> Communication:
    """Get a Communication by id."""
    comm = get_communication(comm_id)
    if not comm:
        raise HTTPException(status_code=404, detail="Communication not found")
    return comm
