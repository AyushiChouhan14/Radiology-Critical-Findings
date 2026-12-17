"""Postgres-backed store (Phase 2). Same interface as store.py."""
from datetime import datetime
from typing import Optional, List
from uuid import uuid4

from sqlalchemy import select, delete
from app.db.base import SessionLocal
from app.db.models_orm import ReportModel, TaskModel, CommunicationModel, AuditLogModel
from app.models.fhir.diagnostic_report import DiagnosticReport, Reference as DRRef
from app.models.fhir.task import Task, Reference as TaskRef, TaskOutput
from app.models.fhir.communication import Communication, Reference as CommRef, CommunicationPayload


def _generate_id(prefix: str = "") -> str:
    return f"{prefix}{uuid4().hex[:12]}" if prefix else uuid4().hex[:12]


def _audit(db, action: str, entity_type: str, entity_id: Optional[str], user_id: Optional[str], details: Optional[dict] = None):
    try:
        db.add(AuditLogModel(action=action, entity_type=entity_type, entity_id=entity_id, user_id=user_id, details=details))
        db.commit()
    except Exception:
        db.rollback()


def save_report(report: DiagnosticReport, user_id: Optional[str] = None) -> DiagnosticReport:
    raw = report.model_dump(exclude_none=True)
    if not raw.get("id"):
        raw["id"] = _generate_id("report-")
    if not raw.get("issued"):
        raw["issued"] = datetime.utcnow().isoformat()
    db = SessionLocal()
    try:
        r = db.get(ReportModel, raw["id"])
        if r:
            r.payload = raw
            r.issued = raw.get("issued")
        else:
            db.add(ReportModel(id=raw["id"], payload=raw, issued=raw.get("issued")))
        _audit(db, "report.create", "Report", raw["id"], user_id, {"critical": raw.get("critical")})
        db.commit()
        return DiagnosticReport(**raw)
    finally:
        db.close()


def get_report(report_id: str) -> Optional[DiagnosticReport]:
    db = SessionLocal()
    try:
        r = db.get(ReportModel, report_id)
        return DiagnosticReport(**r.payload) if r else None
    finally:
        db.close()


def list_reports(limit: int = 100) -> List[DiagnosticReport]:
    db = SessionLocal()
    try:
        rows = db.execute(select(ReportModel).order_by(ReportModel.issued.desc()).limit(limit)).scalars().all()
        return [DiagnosticReport(**r.payload) for r in rows]
    finally:
        db.close()


def save_task(task: Task, user_id: Optional[str] = None) -> Task:
    raw = task.model_dump(exclude_none=True)
    if not raw.get("id"):
        raw["id"] = _generate_id("task-")
    now = datetime.utcnow().isoformat()
    if not raw.get("authoredOn"):
        raw["authoredOn"] = now
    raw["lastModified"] = now
    focus_ref = (raw.get("focus") or {}).get("reference") if isinstance(raw.get("focus"), dict) else None
    db = SessionLocal()
    try:
        t = db.get(TaskModel, raw["id"])
        if t:
            t.payload = raw
            t.status = raw.get("status")
            t.focus_reference = focus_ref
            t.authored_on = raw.get("authoredOn")
            t.last_modified = raw.get("lastModified")
        else:
            db.add(TaskModel(id=raw["id"], payload=raw, status=raw.get("status"), focus_reference=focus_ref, authored_on=raw.get("authoredOn"), last_modified=raw.get("lastModified")))
        _audit(db, "task.create", "Task", raw["id"], user_id)
        db.commit()
        return Task(**raw)
    finally:
        db.close()


def get_task(task_id: str) -> Optional[Task]:
    db = SessionLocal()
    try:
        t = db.get(TaskModel, task_id)
        return Task(**t.payload) if t else None
    finally:
        db.close()


def list_tasks(owner_id: Optional[str] = None, status: Optional[str] = None, limit: int = 100) -> List[Task]:
    db = SessionLocal()
    try:
        q = select(TaskModel).order_by(TaskModel.last_modified.desc(), TaskModel.authored_on.desc())
        if status:
            q = q.where(TaskModel.status == status)
        rows = db.execute(q.limit(limit * 2 if owner_id else limit)).scalars().all()
        out = [Task(**r.payload) for r in rows]
        if owner_id:
            def owned(t: Task) -> bool:
                o = (t.owner or {}) if isinstance(t.owner, dict) else {}
                f = (t.for_ref or {}) if isinstance(t.for_ref, dict) else {}
                if hasattr(t, "owner") and t.owner:
                    o = t.owner.model_dump() if hasattr(t.owner, "model_dump") else (t.owner or {})
                if hasattr(t, "for_ref") and t.for_ref:
                    f = t.for_ref.model_dump() if hasattr(t.for_ref, "model_dump") else (t.for_ref or {})
                ref = (o.get("reference") or "") + (f.get("reference") or "")
                disp = (o.get("display") or "") + (f.get("display") or "")
                return owner_id in ref or owner_id in disp
            out = [t for t in out if owned(t)]
        return out[:limit]
    finally:
        db.close()


def update_task(task_id: str, update: dict, user_id: Optional[str] = None) -> Optional[Task]:
    db = SessionLocal()
    try:
        t = db.get(TaskModel, task_id)
        if not t:
            return None
        raw = dict(t.payload)
        raw["lastModified"] = datetime.utcnow().isoformat()
        for k, v in update.items():
            if v is not None:
                raw[k] = v
        t.payload = raw
        t.status = raw.get("status")
        t.focus_reference = (raw.get("focus") or {}).get("reference") if isinstance(raw.get("focus"), dict) else None
        t.last_modified = raw.get("lastModified")
        _audit(db, "task.update", "Task", task_id, user_id, {"status": raw.get("status")})
        db.commit()
        return Task(**raw)
    finally:
        db.close()


def has_active_escalation(report_id: str) -> bool:
    ref = f"DiagnosticReport/{report_id}"
    db = SessionLocal()
    try:
        q = select(TaskModel).where(TaskModel.focus_reference == ref, TaskModel.status.in_(["requested", "accepted"])).limit(1)
        r = db.execute(q).scalars().first()
        return r is not None
    finally:
        db.close()


def get_active_escalation_task_for_report(report_id: str) -> Optional[Task]:
    ref = f"DiagnosticReport/{report_id}"
    db = SessionLocal()
    try:
        q = select(TaskModel).where(TaskModel.focus_reference == ref, TaskModel.status.in_(["requested", "accepted"])).limit(1)
        row = db.execute(q).scalars().first()
        return Task(**row.payload) if row else None
    finally:
        db.close()


def save_communication(comm: Communication, delivery_status: Optional[str] = None) -> Communication:
    raw = comm.model_dump(exclude_none=True)
    if not raw.get("id"):
        raw["id"] = _generate_id("comm-")
    if not raw.get("sent"):
        raw["sent"] = datetime.utcnow().isoformat()
    status = delivery_status or "pending"
    db = SessionLocal()
    try:
        c = db.get(CommunicationModel, raw["id"])
        if c:
            c.payload = raw
            c.sent = raw.get("sent")
            c.delivery_status = status
        else:
            db.add(CommunicationModel(id=raw["id"], payload=raw, sent=raw.get("sent"), delivery_status=status))
        db.commit()
        return Communication(**raw)
    finally:
        db.close()


def list_communications(limit: int = 100) -> List[Communication]:
    db = SessionLocal()
    try:
        rows = db.execute(select(CommunicationModel).order_by(CommunicationModel.sent.desc()).limit(limit)).scalars().all()
        out = []
        for r in rows:
            d = dict(r.payload)
            d["delivery_status"] = r.delivery_status
            out.append(Communication(**d))
        return out
    finally:
        db.close()


def get_communication(comm_id: str) -> Optional[Communication]:
    db = SessionLocal()
    try:
        c = db.get(CommunicationModel, comm_id)
        if not c:
            return None
        d = dict(c.payload)
        d["delivery_status"] = c.delivery_status
        return Communication(**d)
    finally:
        db.close()


def list_audit_log(limit: int = 100):
    """Phase 2: List recent audit log entries."""
    db = SessionLocal()
    try:
        from sqlalchemy import select, desc
        rows = db.execute(
            select(AuditLogModel).order_by(desc(AuditLogModel.created_at)).limit(limit)
        ).scalars().all()
        return [{"id": r.id, "action": r.action, "entity_type": r.entity_type, "entity_id": r.entity_id, "user_id": r.user_id, "details": r.details, "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]
    finally:
        db.close()


def update_communication_delivery_status(comm_id: str, delivery_status: str) -> None:
    """Phase 2: Set delivery_status on a communication (e.g. after webhook send)."""
    db = SessionLocal()
    try:
        c = db.get(CommunicationModel, comm_id)
        if c:
            c.delivery_status = delivery_status
            db.commit()
    finally:
        db.close()


def clear_all() -> None:
    db = SessionLocal()
    try:
        db.execute(delete(ReportModel))
        db.execute(delete(TaskModel))
        db.execute(delete(CommunicationModel))
        db.execute(delete(AuditLogModel))
        db.commit()
    finally:
        db.close()


def seed_demo_data() -> None:
    db = SessionLocal()
    try:
        if db.execute(select(ReportModel).limit(1)).scalars().first():
            return
    finally:
        db.close()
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
