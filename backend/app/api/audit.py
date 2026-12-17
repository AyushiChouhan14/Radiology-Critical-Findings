"""Phase 2: Audit log endpoint (when DB is used)."""
from fastapi import APIRouter

from app.config import settings
from app.services.store import list_audit_log

router = APIRouter(prefix="/custom", tags=["custom"])


@router.get("/audit-log")
def get_audit_log(limit: int = 100):
    """List recent audit log entries. Returns data only when DATABASE_URL is set."""
    if not getattr(settings, "database_url", None):
        return []
    return list_audit_log(limit=limit)
