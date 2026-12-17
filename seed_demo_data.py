#!/usr/bin/env python3
"""
Seed Supabase with demo radiology data for presentations.
Safe to run multiple times (upserts on primary keys).

Usage (from project root):
  pip install supabase python-dotenv
  python seed_demo_data.py

Requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY) in .env
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv

_root = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_root, ".env"))

try:
    from supabase import create_client
except ImportError:
    print("Install dependencies: pip install supabase python-dotenv")
    sys.exit(1)

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_ANON_KEY", "")

# Stable IDs so upsert replaces previous demo rows
REPORT_1 = "demo-seed-report-1"
REPORT_2 = "demo-seed-report-2"
REPORT_3 = "demo-seed-report-3"
TASK_1 = "demo-seed-task-1"
TASK_2 = "demo-seed-task-2"
COMM_1 = "demo-seed-comm-1"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> None:
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("Error: Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY) in .env")
        sys.exit(1)

    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    issued = _now_iso()
    authored = issued

    reports = [
        {
            "id": REPORT_1,
            "issued": issued,
            "payload": {
                "id": REPORT_1,
                "conclusion": "CT head: No acute intracranial hemorrhage. Incidental note: small meningioma.",
                "critical": False,
                "ordering_physician_id": "physician-1",
                "patient_id": "DEMO-1001",
                "patient_name": "Demo Patient A",
                "status": "final",
            },
        },
        {
            "id": REPORT_2,
            "issued": issued,
            "payload": {
                "id": REPORT_2,
                "conclusion": "CT chest: Large right pneumothorax with mediastinal shift. Recommend urgent clinical correlation.",
                "critical": True,
                "ordering_physician_id": "physician-1",
                "patient_id": "DEMO-1002",
                "patient_name": "Demo Patient B",
                "status": "final",
            },
        },
        {
            "id": REPORT_3,
            "issued": issued,
            "payload": {
                "id": REPORT_3,
                "conclusion": "MRI brain: Acute territorial infarct in left MCA distribution.",
                "critical": True,
                "ordering_physician_id": "physician-1",
                "patient_id": "DEMO-1003",
                "patient_name": "Demo Patient C",
                "status": "final",
            },
        },
    ]

    task_payload_1 = {
        "resourceType": "Task",
        "id": TASK_1,
        "intent": "order",
        "status": "requested",
        "description": "Critical finding in report demo-seed-report-2. Please acknowledge.",
        "focus": {"reference": f"DiagnosticReport/{REPORT_2}", "display": REPORT_2},
        "for_ref": {"reference": "Practitioner/physician-1", "display": "physician-1"},
        "owner": {"reference": "Practitioner/physician-1", "display": "physician-1"},
        "authoredOn": authored,
        "lastModified": authored,
        "escalation_level": 0,
    }
    task_payload_2 = {
        "resourceType": "Task",
        "id": TASK_2,
        "intent": "order",
        "status": "requested",
        "description": "Critical finding in report demo-seed-report-3. Please acknowledge.",
        "focus": {"reference": f"DiagnosticReport/{REPORT_3}", "display": REPORT_3},
        "for_ref": {"reference": "Practitioner/physician-1", "display": "physician-1"},
        "owner": {"reference": "Practitioner/physician-1", "display": "physician-1"},
        "authoredOn": authored,
        "lastModified": authored,
        "escalation_level": 0,
    }

    tasks = [
        {
            "id": TASK_1,
            "status": "requested",
            "focus_reference": f"DiagnosticReport/{REPORT_2}",
            "authored_on": authored,
            "last_modified": authored,
            "payload": task_payload_1,
        },
        {
            "id": TASK_2,
            "status": "requested",
            "focus_reference": f"DiagnosticReport/{REPORT_3}",
            "authored_on": authored,
            "last_modified": authored,
            "payload": task_payload_2,
        },
    ]

    # Payload shape compatible with Admin communications tab (nested payload list)
    comm_payload = {
        "resourceType": "Communication",
        "id": COMM_1,
        "status": "completed",
        "sent": issued,
        "payload": [
            {
                "contentString": "Demo seed: Critical finding notification sent to ordering physician (demo-seed-report-2).",
            }
        ],
    }

    audit_details = {
        "source": "seed_demo_data",
        "message": "Demo audit entry for manager presentation",
        "report_ids": [REPORT_2, REPORT_3],
    }

    for row in reports:
        sb.table("reports").upsert(row, on_conflict="id").execute()

    for row in tasks:
        sb.table("tasks").upsert(row, on_conflict="id").execute()

    # Avoid duplicate demo audit rows on re-run
    try:
        sb.table("audit_log").delete().eq("entity_id", "demo-seed-batch").execute()
    except Exception:
        pass

    sb.table("communications").upsert(
        {
            "id": COMM_1,
            "payload": comm_payload,
            "sent": issued,
            "delivery_status": "sent",
        },
        on_conflict="id",
    ).execute()

    sb.table("audit_log").insert(
        {
            "action": "demo_seed",
            "entity_type": "system",
            "entity_id": "demo-seed-batch",
            "user_id": "demo-script",
            "details": audit_details,
        }
    ).execute()

    print("Demo data seeded successfully!")
    print(json.dumps({"reports": [REPORT_1, REPORT_2, REPORT_3], "tasks": [TASK_1, TASK_2], "communication": COMM_1}, indent=2))


if __name__ == "__main__":
    main()
