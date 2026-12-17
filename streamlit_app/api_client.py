"""API client for HIMSS platform: n8n webhook (writes) + Supabase (reads).
Streamlit UI uses this layer only; no backend or escalation logic in app."""
import json
import os
from datetime import datetime, timezone

import requests
from supabase import create_client, Client

# --- Config ---

N8N_WEBHOOK_URL_SUBMIT_REPORT = "http://localhost:5678/webhook-test/radiology-submit-report"
N8N_WEBHOOK_URL_ACKNOWLEDGE_TASK = "http://localhost:5678/webhook-test/radiology-acknowledge-task"
N8N_WEBHOOK_URL_COMPLETE_TASK = "http://localhost:5678/webhook-test/complete-task"

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_ANON_KEY", "")

OVERDUE_HOURS = int(os.environ.get("OVERDUE_HOURS", "24"))

WEBHOOK_TIMEOUT_SECONDS = 10


def _supabase() -> Client:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY) must be set.")
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def _webhook_post(url: str, body: dict) -> dict:
    """POST to n8n webhook. Returns {ok: True, ...response} on success or {ok: False, error, ...} on failure."""
    if not url:
        return {
            "ok": False,
            "error": "Webhook URL is not configured. Set the N8N_WEBHOOK_URL_* environment variable for this action.",
            "code": "missing_url",
        }
    try:
        r = requests.post(url, json=body, timeout=WEBHOOK_TIMEOUT_SECONDS)
        try:
            r.raise_for_status()
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else 0
            if status == 409:
                return {
                    "ok": False,
                    "error": "Active escalation already exists for this report.",
                    "code": 409,
                }
            detail = ""
            if e.response is not None and e.response.content:
                try:
                    detail = e.response.text[:200]
                except Exception:
                    pass
            return {
                "ok": False,
                "error": f"The workflow returned an error (HTTP {status}). Please try again or contact support.",
                "code": status,
                "detail": detail or None,
            }
        data = r.json() if r.content else {}
        if isinstance(data, dict):
            return {"ok": True, **data}
        return {"ok": True, "data": data}
    except requests.Timeout:
        return {
            "ok": False,
            "error": "The request timed out. Check that n8n is running and reachable.",
            "code": "timeout",
        }
    except requests.RequestException as e:
        return {
            "ok": False,
            "error": f"Could not reach the workflow: {e!s}",
            "code": "request",
        }
    except (ValueError, json.JSONDecodeError):
        return {
            "ok": False,
            "error": "The workflow returned an invalid response.",
            "code": "invalid_response",
        }


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def _is_overdue(task: dict) -> bool:
    """True if task is requested/accepted and authoredOn is older than OVERDUE_HOURS."""
    status = (task.get("status") or "").lower()
    if status not in ("requested", "accepted"):
        return False
    auth = _parse_iso(task.get("authoredOn") or task.get("authored_on"))
    if not auth:
        return False
    if auth.tzinfo is None:
        auth = auth.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - auth).total_seconds() > OVERDUE_HOURS * 3600


def _task_with_overdue(task: dict) -> dict:
    out = dict(task)
    out["overdue"] = _is_overdue(task)
    return out


def _ensure_dict(val) -> dict:
    """Parse payload if it came back from Supabase as a JSON string instead of a dict."""
    if isinstance(val, dict):
        return val
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            if isinstance(parsed, dict):
                return parsed
        except (json.JSONDecodeError, TypeError):
            pass
    return {}


# --- Writes (n8n webhook) ---


def create_report(
    patient_id: str | None,
    patient_name: str | None,
    conclusion: str,
    critical: bool,
    ordering_physician_id: str | None = None,
    attachment_filename: str | None = None,
    attachment_content: str | None = None,
) -> dict:

    payload = {
        "patient_id": patient_id,
        "patient_name": patient_name,
        "conclusion": conclusion,
        "critical": critical,
        "ordering_physician_id": ordering_physician_id,
        "status": "final",
    }

    if attachment_filename is not None:
        payload["attachment_filename"] = attachment_filename

    if attachment_content is not None:
        payload["attachment_content"] = attachment_content

    return _webhook_post(
        N8N_WEBHOOK_URL_SUBMIT_REPORT,
        {"payload": payload}
    )


def acknowledge_task(task_id: str, accepted_by: str) -> dict:
    return _webhook_post(
        N8N_WEBHOOK_URL_ACKNOWLEDGE_TASK,
        {"task_id": task_id, "accepted_by": accepted_by}
    )


def complete_task(task_id: str, output_value_string: str, completed_by: str) -> dict:
    output = [{"valueString": output_value_string or "Acknowledged."}]

    return _webhook_post(
        N8N_WEBHOOK_URL_COMPLETE_TASK,
        {
            "task_id": task_id,
            "output": output,
            "completed_by": completed_by
        }
    )


# --- Reads (Supabase) ---


def list_reports() -> list[dict]:
    """List reports from Supabase (newest first)."""
    sb = _supabase()
    r = sb.table("reports").select("id, payload, issued").order("issued", desc=True).limit(100).execute()
    out = []
    for row in (r.data or []):
        p = _ensure_dict(row.get("payload"))
        if not p.get("id"):
            p = {**p, "id": row.get("id")}
        if "issued" not in p and row.get("issued"):
            p = {**p, "issued": row["issued"]}
        out.append(p)
    return out


def get_report(report_id: str) -> dict | None:
    """Get one report by id from Supabase."""
    sb = _supabase()
    r = sb.table("reports").select("id, payload, issued").eq("id", report_id).limit(1).execute()
    rows = r.data or []
    if not rows:
        return None
    row = rows[0]
    p = _ensure_dict(row.get("payload"))
    if not p.get("id"):
        p = {**p, "id": row.get("id")}
    if "issued" not in p and row.get("issued"):
        p = {**p, "issued": row["issued"]}
    return p


def list_tasks(owner: str | None = None, status: str | None = None) -> list[dict]:
    """List tasks from Supabase, optionally filtered by owner and status. Adds overdue flag."""
    sb = _supabase()
    q = sb.table("tasks").select("id, payload, status, focus_reference, authored_on, last_modified").order("last_modified", desc=True).order("authored_on", desc=True).limit(200)
    if status:
        q = q.eq("status", status)
    r = q.execute()
    out = []
    for row in (r.data or []):
        p = _ensure_dict(row.get("payload"))
        if not p.get("id"):
            p = {**p, "id": row.get("id")}
        for k in ("status", "authoredOn", "lastModified"):
            if k not in p and row.get("authored_on" if k == "authoredOn" else "last_modified" if k == "lastModified" else "status") is not None:
                if k == "authoredOn":
                    p["authoredOn"] = row.get("authored_on")
                elif k == "lastModified":
                    p["lastModified"] = row.get("last_modified")
                elif k == "status":
                    p["status"] = row.get("status")
        if owner:
            o = p.get("owner") or {}
            f = p.get("for_ref") or p.get("for") or {}
            if isinstance(o, dict) and isinstance(f, dict):
                ref = (o.get("reference") or "") + (f.get("reference") or "")
                disp = (o.get("display") or "") + (f.get("display") or "")
                if owner not in ref and owner not in disp:
                    continue
            else:
                continue
        out.append(_task_with_overdue(p))
    return out


def get_task(task_id: str) -> dict | None:
    """Get one task by id from Supabase. Adds overdue flag."""
    sb = _supabase()
    r = sb.table("tasks").select("id, payload, status, authored_on, last_modified").eq("id", task_id).limit(1).execute()
    rows = r.data or []
    if not rows:
        return None
    row = rows[0]
    p = _ensure_dict(row.get("payload"))
    if not p.get("id"):
        p = {**p, "id": row.get("id")}
    if "authoredOn" not in p and row.get("authored_on"):
        p = {**p, "authoredOn": row["authored_on"]}
    if "lastModified" not in p and row.get("last_modified"):
        p = {**p, "lastModified": row["last_modified"]}
    if "status" not in p and row.get("status"):
        p = {**p, "status": row["status"]}
    return _task_with_overdue(p)


def list_communications() -> list[dict]:
    """List communications from Supabase (newest first)."""
    sb = _supabase()
    r = sb.table("communications").select("id, payload, sent, delivery_status").order("sent", desc=True).limit(100).execute()
    out = []
    for row in (r.data or []):
        p = _ensure_dict(row.get("payload"))
        if not p.get("id"):
            p = {**p, "id": row.get("id")}
        if "sent" not in p and row.get("sent"):
            p = {**p, "sent": row["sent"]}
        if row.get("delivery_status") is not None:
            p["delivery_status"] = row["delivery_status"]
        out.append(p)
    return out


def list_audit_log(limit: int = 100) -> list[dict]:
    """List audit log entries from Supabase (newest first)."""
    sb = _supabase()
    r = sb.table("audit_log").select("*").order("created_at", desc=True).limit(limit).execute()
    return list(r.data or [])
