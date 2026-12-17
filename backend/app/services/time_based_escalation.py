"""Time-based escalation: find requested tasks older than SLA and escalate to senior physician."""
import logging
import threading
from datetime import datetime, timezone

from app.config import settings
from app.services.store import list_tasks
from app.services.escalation import escalate_overdue_task_to_senior

logger = logging.getLogger(__name__)

# Lock so only one run at a time (background-safe)
_escalation_lock = threading.Lock()
_stop_event = threading.Event()


def _parse_datetime(value) -> datetime | None:
    """Parse authoredOn from store (may be str or datetime). Returns naive UTC for comparison."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
        except Exception:
            return None
    return None


def _is_overdue(task, sla_minutes: int) -> bool:
    """True if task is requested and authoredOn is older than sla_minutes."""
    if task.status != "requested":
        return False
    auth = _parse_datetime(getattr(task, "authoredOn", None))
    if not auth:
        return False
    now = datetime.utcnow()
    delta_seconds = (now - auth).total_seconds()
    return delta_seconds > (sla_minutes * 60)


def is_task_overdue(task) -> bool:
    """Computed overdue flag: status is requested and now - authoredOn > SLA minutes. For API response."""
    sla = getattr(settings, "escalation_sla_minutes", 15)
    return _is_overdue(task, sla)


def run_time_based_escalation() -> int:
    """
    Find tasks with status=requested and created more than escalation_sla_minutes ago.
    For each: create new task for senior physician + communication, set original to escalated.
    Returns count of tasks escalated this run.
    """
    sla = getattr(settings, "escalation_sla_minutes", 15)
    senior_id = getattr(settings, "default_senior_physician_id", "physician-senior-1")
    requested = list_tasks(status="requested", limit=500)
    escalated_count = 0
    for task in requested:
        if not task.id:
            continue
        if not _is_overdue(task, sla):
            continue
        if getattr(task, "escalation_level", 0) >= 1:
            continue
        owner_ref = (getattr(task, "owner") or None) and getattr(task.owner, "reference", "") or ""
        owner_disp = (getattr(task, "owner") or None) and getattr(task.owner, "display", "") or ""
        if senior_id in owner_ref or senior_id in owner_disp:
            continue
        with _escalation_lock:
            try:
                escalate_overdue_task_to_senior(task.id)
                escalated_count += 1
                logger.info("Time-based escalation: task %s escalated to senior", task.id)
            except Exception as e:
                logger.warning("Time-based escalation failed for task %s: %s", task.id, e)
    return escalated_count


def _background_loop(interval_seconds: int = 60) -> None:
    """Run escalation check every interval_seconds until stop event."""
    while not _stop_event.wait(interval_seconds):
        try:
            run_time_based_escalation()
        except Exception as e:
            logger.exception("Time-based escalation loop error: %s", e)


def start_background_escalation_check(interval_seconds: int = 60) -> None:
    """Start a daemon thread that runs time-based escalation periodically."""
    thread = threading.Thread(
        target=_background_loop,
        args=(interval_seconds,),
        daemon=True,
        name="time_based_escalation",
    )
    thread.start()
    logger.info("Time-based escalation background started (interval=%ss)", interval_seconds)


def stop_background_escalation_check() -> None:
    """Signal the background loop to stop (e.g. on shutdown)."""
    _stop_event.set()
