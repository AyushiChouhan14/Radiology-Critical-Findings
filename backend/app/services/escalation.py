"""Escalation logic: on critical finding create Task + optional Communication.
Time-based escalation to senior physician is in time_based_escalation module."""
from datetime import datetime

from app.config import settings
from app.models.fhir.task import Task, Reference as TaskRef, TaskOutput
from app.models.fhir.communication import Communication, CommunicationPayload, Reference as CommRef
from app.services.store import (
    get_report,
    get_task,
    save_task,
    save_communication,
    update_task,
    has_active_escalation,
    get_active_escalation_task_for_report,
    update_communication_delivery_status,
)


def escalate_critical_finding(
    report_id: str,
    ordering_physician_id: str | None = None,
    message: str | None = None,
) -> tuple[str, str | None]:
    """
    Create a Task (escalation) and a Communication (notification record) for a critical finding.
    Returns (task_id, communication_id).
    """
    report = get_report(report_id)
    if not report:
        raise ValueError(f"Report not found: {report_id}")
    if has_active_escalation(report_id):
        raise ValueError("Active escalation already exists for this report.")

    physician_id = ordering_physician_id or report.ordering_physician_id or settings.default_ordering_physician_id
    focus_ref = TaskRef(reference=f"DiagnosticReport/{report_id}", display=report_id)
    for_ref = TaskRef(reference=f"Practitioner/{physician_id}", display=physician_id)
    owner_ref = TaskRef(reference=f"Practitioner/{physician_id}", display=physician_id)

    task = Task(
        intent="order",
        status="requested",
        description=message or f"Critical finding in report {report_id}. Please acknowledge.",
        focus=focus_ref,
        for_ref=for_ref,
        owner=owner_ref,
        authoredOn=datetime.utcnow(),
        escalation_level=0,
    )
    saved_task = save_task(task)
    task_id = saved_task.id

    payload_text = message or f"Critical radiology finding in report {report_id}. Task {task_id} created."
    comm = Communication(
        status="completed",
        payload=[CommunicationPayload(contentString=payload_text)],
        recipient=[CommRef(reference=f"Practitioner/{physician_id}", display=physician_id)],
        sent=datetime.utcnow(),
        about=[CommRef(reference=f"DiagnosticReport/{report_id}")],
    )
    saved_comm = save_communication(comm)
    comm_id = saved_comm.id
    try:
        from app.services.notifications import send_task_created_alert
        ds = send_task_created_alert(task_id, report_id, physician_id, payload_text)
        update_communication_delivery_status(comm_id, ds)
    except Exception:
        pass

    return task_id, comm_id


def escalate_overdue_task_to_senior(original_task_id: str) -> tuple[str, str]:
    """
    Second-level escalation: create a new Task for senior physician and Communication,
    then mark the original task as status=escalated with escalated_at.
    Does NOT remove or replace the original task.
    Returns (new_task_id, new_communication_id).
    """
    original = get_task(original_task_id)
    if not original or original.status != "requested":
        raise ValueError(f"Task not found or not in requested state: {original_task_id}")

    report_id = None
    if original.focus and getattr(original.focus, "reference", None):
        ref = original.focus.reference or ""
        if ref.startswith("DiagnosticReport/"):
            report_id = ref.replace("DiagnosticReport/", "", 1)
    if report_id:
        existing = get_active_escalation_task_for_report(report_id)
        if existing and existing.id != original_task_id:
            raise ValueError("Active escalation already exists for this report.")

    senior_id = settings.default_senior_physician_id
    focus_ref = original.focus
    for_ref = TaskRef(reference=f"Practitioner/{senior_id}", display=senior_id)
    owner_ref = TaskRef(reference=f"Practitioner/{senior_id}", display=senior_id)

    new_task = Task(
        intent="order",
        status="requested",
        description=f"Escalated from task {original_task_id}: {original.description or 'Critical finding.'}",
        focus=focus_ref,
        for_ref=for_ref,
        owner=owner_ref,
        authoredOn=datetime.utcnow(),
        escalation_level=1,
    )
    saved_new = save_task(new_task)
    new_task_id = saved_new.id

    payload_text = f"Critical finding escalated to senior physician. Original task {original_task_id}. New task {new_task_id}."
    comm = Communication(
        status="completed",
        payload=[CommunicationPayload(contentString=payload_text)],
        recipient=[CommRef(reference=f"Practitioner/{senior_id}", display=senior_id)],
        sent=datetime.utcnow(),
        about=[CommRef(reference=f"Task/{original_task_id}")],
    )
    saved_comm = save_communication(comm)
    try:
        from app.services.notifications import send_task_escalated_alert
        ds = send_task_escalated_alert(new_task_id, original_task_id, senior_id, payload_text)
        update_communication_delivery_status(saved_comm.id, ds)
    except Exception:
        pass

    now = datetime.utcnow()
    update_task(original_task_id, {
        "status": "escalated",
        "escalated_at": now,
        "escalated_by": "system",
    })

    return new_task_id, saved_comm.id
