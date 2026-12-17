"""In-memory store for DiagnosticReports, Tasks, Communications. Replace with DB/FHIR server later.
Phase 2: When DATABASE_URL is set, delegates to store_db (Postgres)."""
from datetime import datetime
from typing import Optional, List
from uuid import uuid4

from app.config import settings
from app.models.fhir.diagnostic_report import DiagnosticReport, Reference as DRRef
from app.models.fhir.task import Task, Reference as TaskRef, TaskOutput
from app.models.fhir.communication import Communication, Reference as CommRef, CommunicationPayload


def _generate_id(prefix: str = "") -> str:
    return f"{prefix}{uuid4().hex[:12]}" if prefix else uuid4().hex[:12]


# In-memory storage
_reports: dict[str, dict] = {}
_tasks: dict[str, dict] = {}
_communications: dict[str, dict] = {}


def save_report(report: DiagnosticReport, user_id: Optional[str] = None) -> DiagnosticReport:
    """Persist a DiagnosticReport; assign id and issued if missing. user_id used for audit when using DB."""
    raw = report.model_dump(exclude_none=True)
    if not raw.get("id"):
        raw["id"] = _generate_id("report-")
    if not raw.get("issued"):
        raw["issued"] = datetime.utcnow().isoformat()
    _reports[raw["id"]] = raw
    return DiagnosticReport(**raw)


def get_report(report_id: str) -> Optional[DiagnosticReport]:
    """Get a DiagnosticReport by id."""
    raw = _reports.get(report_id)
    return DiagnosticReport(**raw) if raw else None


def list_reports(limit: int = 100) -> List[DiagnosticReport]:
    """List all reports (newest first)."""
    items = sorted(_reports.values(), key=lambda x: x.get("issued") or "", reverse=True)
    return [DiagnosticReport(**r) for r in items[:limit]]


def save_task(task: Task, user_id: Optional[str] = None) -> Task:
    """Persist a Task; assign id and timestamps if missing. user_id used for audit when using DB."""
    raw = task.model_dump(exclude_none=True)
    if "for_ref" in raw:
        raw["for_ref"] = raw["for_ref"]  # keep as for_ref in storage
    if not raw.get("id"):
        raw["id"] = _generate_id("task-")
    now = datetime.utcnow().isoformat()
    if not raw.get("authoredOn"):
        raw["authoredOn"] = now
    raw["lastModified"] = now
    _tasks[raw["id"]] = raw
    return Task(**raw)


def get_task(task_id: str) -> Optional[Task]:
    """Get a Task by id."""
    raw = _tasks.get(task_id)
    return Task(**raw) if raw else None


def list_tasks(
    owner_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
) -> List[Task]:
    """List tasks, optionally filtered by owner (reference id) and status."""
    items = list(_tasks.values())
    if owner_id:
        def owned(t: dict) -> bool:
            o = t.get("owner") or {}
            f = t.get("for_ref") or {}
            ref = (o.get("reference") or "") + (f.get("reference") or "")
            disp = (o.get("display") or "") + (f.get("display") or "")
            return owner_id in ref or owner_id in disp
        items = [t for t in items if owned(t)]
    if status:
        items = [t for t in items if t.get("status") == status]
    items.sort(key=lambda x: x.get("lastModified") or x.get("authoredOn") or "", reverse=True)
    return [Task(**t) for t in items[:limit]]


def update_task(task_id: str, update: dict, user_id: Optional[str] = None) -> Optional[Task]:
    """Update a task by id. Merges update into existing task. user_id used for audit when using DB."""
    raw = _tasks.get(task_id)
    if not raw:
        return None
    raw["lastModified"] = datetime.utcnow().isoformat()
    for k, v in update.items():
        if v is not None:
            raw[k] = v
    _tasks[task_id] = raw
    return Task(**raw)


def has_active_escalation(report_id: str) -> bool:
    """True if any Task has focus.reference == DiagnosticReport/{report_id} and status in requested, accepted."""
    ref = f"DiagnosticReport/{report_id}"
    for raw in _tasks.values():
        focus = raw.get("focus") or {}
        if focus.get("reference") != ref:
            continue
        if raw.get("status") in ("requested", "accepted"):
            return True
    return False


def get_active_escalation_task_for_report(report_id: str) -> Optional[Task]:
    """Return the first Task for this report with status requested or accepted, or None."""
    ref = f"DiagnosticReport/{report_id}"
    for raw in _tasks.values():
        focus = raw.get("focus") or {}
        if focus.get("reference") != ref:
            continue
        if raw.get("status") in ("requested", "accepted"):
            return Task(**raw)
    return None


def save_communication(comm: Communication, delivery_status: Optional[str] = None) -> Communication:
    """Persist a Communication; assign id and sent if missing. delivery_status used when using DB."""
    raw = comm.model_dump(exclude_none=True)
    if not raw.get("id"):
        raw["id"] = _generate_id("comm-")
    if not raw.get("sent"):
        raw["sent"] = datetime.utcnow().isoformat()
    _communications[raw["id"]] = raw
    return Communication(**raw)


def get_communication(comm_id: str) -> Optional[Communication]:
    """Get a Communication by id."""
    raw = _communications.get(comm_id)
    return Communication(**raw) if raw else None


def list_communications(limit: int = 100) -> List[Communication]:
    """List all communications (newest first)."""
    items = sorted(_communications.values(), key=lambda x: x.get("sent") or "", reverse=True)
    return [Communication(**r) for r in items[:limit]]


def clear_all() -> None:
    """Clear all in-memory data (for tests)."""
    _reports.clear()
    _tasks.clear()
    _communications.clear()


def update_communication_delivery_status(comm_id: str, delivery_status: str) -> None:
    """Phase 2: No-op for in-memory store; used by DB store to record webhook delivery."""
    pass


def list_audit_log(limit: int = 100):
    """Phase 2: Returns [] when in-memory; used by DB store."""
    return []


def seed_demo_data() -> None:
    """Insert demo reports and one critical escalation if store is empty."""
    if _reports:
        return
    from app.models.fhir.diagnostic_report import Reference as DRRef
    r1 = DiagnosticReport(
        status="final",
        conclusion="Chest X-ray within normal limits. No acute cardiopulmonary abnormality.",
        subject=DRRef(reference="Patient/demo-1", display="Jane Doe"),
        critical=False,
        ordering_physician_id="physician-1",
    )
    r2 = DiagnosticReport(
        status="final",
        conclusion="CT chest: Suspicious mass in right lower lobe. Recommend urgent follow-up and biopsy.",
        subject=DRRef(reference="Patient/demo-2", display="John Smith"),
        critical=True,
        ordering_physician_id="physician-1",
    )
    save_report(r1)
    saved_r2 = save_report(r2)
    from app.services.escalation import escalate_critical_finding
    escalate_critical_finding(report_id=saved_r2.id, ordering_physician_id="physician-1")


# Phase 2: delegate to Postgres store when DATABASE_URL is set
if getattr(settings, "database_url", None):
    from app.services import store_db
    _phase2 = [
        "save_report", "get_report", "list_reports",
        "save_task", "get_task", "list_tasks", "update_task",
        "has_active_escalation", "get_active_escalation_task_for_report",
        "save_communication", "get_communication", "list_communications",
        "update_communication_delivery_status", "list_audit_log",
        "clear_all", "seed_demo_data",
    ]
    for _name in _phase2:
        globals()[_name] = getattr(store_db, _name)
