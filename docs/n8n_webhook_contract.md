# n8n Webhook Contract (HIMSS Platform)

The Streamlit app POSTs JSON to three separate n8n webhooks (one URL per action).

## Ready-to-import workflows

Import all three; add your Supabase credential to each workflow’s Supabase nodes; activate each. Then set the three env vars in Streamlit (see Environment below).

| Workflow | Webhook path | File |
|----------|----------------|------|
| Submit report | `radiology-submit-report` | [n8n_workflow_1_submit_report.json](n8n_workflow_1_submit_report.json) |
| Acknowledge task | `radiology-acknowledge-task` | [n8n_workflow_2_acknowledge_task.json](n8n_workflow_2_acknowledge_task.json) |
| Complete task | `radiology-complete-task` | [n8n_workflow_3_complete_task.json](n8n_workflow_3_complete_task.json) |

Request bodies do **not** include an `action` field (see per-action sections below).

## Environment

Set `N8N_WEBHOOK_URL_SUBMIT_REPORT`, `N8N_WEBHOOK_URL_ACKNOWLEDGE_TASK`, and `N8N_WEBHOOK_URL_COMPLETE_TASK` to the full webhook URLs for each workflow.

On the **n8n host** (self-hosted or worker), also set:

- `SUPABASE_URL` — project URL, e.g. `https://<project-ref>.supabase.co` (no trailing slash)
- `SUPABASE_SERVICE_ROLE_KEY` — **service role** secret (used by the **Insert audit log** HTTP nodes in workflows 2 and 3)

Workflows **Acknowledge task** and **Complete task** insert a row into Supabase `audit_log` **after** a successful task update. Those inserts use the REST API with `Authorization: Bearer <SUPABASE_SERVICE_ROLE_KEY>` and `apikey: <same>` — not the anon key. Without these env vars, the HTTP step fails unless you change the node to use another credential strategy.

## Request body

Each webhook receives only the action-specific body (no `action` field).

---

## Actions

### 1. Submit report

**Body:** `{ "payload": { ... } }` only.

```json
{
  "payload": {
    "patient_id": null,
    "patient_name": null,
    "conclusion": "Findings...",
    "critical": true,
    "ordering_physician_id": "physician-1",
    "status": "final"
  }
}
```
**Expected behavior:** Insert a row into Supabase `reports` (generate `id` e.g. `report-<uuid>`, set `issued` to ISO timestamp, store full report as `payload`). If `payload.critical` is true, create an escalation task in `tasks` (and optionally a row in `communications` / `audit_log`). Escalation logic (who gets the task, time-based escalation) runs in n8n.

**Response (JSON):**
```json
{
  "report_id": "report-abc123",
  "task_id": "task-xyz789"
}
```
If not critical, `task_id` may be omitted.

---

### 2. Acknowledge task

**Body:**
```json
{
  "task_id": "task-xyz789",
  "accepted_by": "physician-1"
}
```

**Expected behavior:** Update the task in Supabase `tasks`: set `payload.status` to `"accepted"`, set `accepted_at` (ISO), set `accepted_by` to the given value. Update `last_modified`.

**Side effect:** Insert one row into `audit_log` with `action = acknowledged`, `entity_type = Task`, `entity_id = task_id`, `user_id = accepted_by`, `created_at = now()` (see [supabase_schema.sql](supabase_schema.sql) column names).

**Response (JSON):**
```json
{ "ok": true }
```

---

### 3. Complete task

**Body:**
```json
{
  "task_id": "task-xyz789",
  "output": [{ "valueString": "Acknowledged." }],
  "completed_by": "physician-1"
}
```

**Expected behavior:** Update the task in Supabase `tasks`: set `payload.status` to `"completed"`, set `payload.output` to the given array, set `completed_at` (ISO), set `completed_by`. Update `last_modified`.

**Side effect:** Insert one row into `audit_log` with `action = completed`, `entity_type = Task`, `entity_id = task_id`, `user_id = completed_by`, `details` containing the `output` (and optional `note` if present), `created_at = now()`.

**Response (JSON):**
```json
{ "ok": true }
```

---

## Supabase table shapes

See [supabase_schema.sql](supabase_schema.sql). Streamlit reads from `reports`, `tasks`, `communications`, and `audit_log`. Payloads should match the FHIR-style shapes used by the UI (e.g. task has `focus`, `owner`, `for_ref`, `status`, `description`, `authoredOn`, `accepted_at`, `completed_at`, `output`).
