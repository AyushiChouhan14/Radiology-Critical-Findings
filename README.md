# Radiology Critical Findings Escalation Workflow

HIMSS use case: Radiology Critical Findings Escalation. **Streamlit UI** → **n8n webhook** (writes) + **Supabase** (reads). Escalation logic runs in n8n; no backend required.

## Architecture (HIMSS platform)

- **Streamlit** – UI only (Radiologist, Physician, Admin). No escalation logic.
- **n8n webhook** – Receives POSTs for: submit report, acknowledge task, complete task. Workflow writes to Supabase and implements escalation.
- **Supabase** – Stores reports, tasks, communications, audit_log. Streamlit reads from here.

## Quick start

### 1. Supabase

Create a project and run the schema in the SQL Editor: [docs/supabase_schema.sql](docs/supabase_schema.sql).

### 2. n8n

Import [docs/n8n_workflow_1_submit_report.json](docs/n8n_workflow_1_submit_report.json), [docs/n8n_workflow_2_acknowledge_task.json](docs/n8n_workflow_2_acknowledge_task.json), [docs/n8n_workflow_3_complete_task.json](docs/n8n_workflow_3_complete_task.json). Add Supabase credential to each; activate all three. Set `N8N_WEBHOOK_URL_SUBMIT_REPORT`, `N8N_WEBHOOK_URL_ACKNOWLEDGE_TASK`, `N8N_WEBHOOK_URL_COMPLETE_TASK` in Streamlit env.

**Overdue reminder (email):** Import [docs/n8n_workflow_4_overdue_reminder_email.json](docs/n8n_workflow_4_overdue_reminder_email.json) to send email reminders when physicians have overdue critical tasks. Runs on a schedule (default: every 30 min), queries Supabase for tasks with status `requested`/`accepted` older than 24 hours, and emails the assigned physician. Configure: (1) Supabase credential on “Get all tasks”, (2) SMTP credential on “Send reminder email”, (3) edit the `physicianEmails` map in the “Filter overdue and map to email” Code node (physician ID → email address), and (4) set “From” email on the Send Email node. Save and **publish** the workflow for the schedule to run.

### 3. Streamlit UI

```bash
cd streamlit_app
pip install -r requirements.txt
export N8N_WEBHOOK_URL_SUBMIT_REPORT=https://your-n8n.example.com/webhook/radiology-submit-report
export N8N_WEBHOOK_URL_ACKNOWLEDGE_TASK=https://your-n8n.example.com/webhook/radiology-acknowledge-task
export N8N_WEBHOOK_URL_COMPLETE_TASK=https://your-n8n.example.com/webhook/radiology-complete-task
export SUPABASE_URL=https://xxxx.supabase.co
export SUPABASE_SERVICE_ROLE_KEY=eyJ...
streamlit run app.py
```

Run from project root: `streamlit run streamlit_app/app.py`

- **Radiologist**: submit reports (POST to n8n); if critical, n8n creates tasks in Supabase.
- **Physician**: view tasks from Supabase, Accept/Complete via n8n webhook.
- **Admin**: view reports, tasks, communications, audit log from Supabase.

## Environment

See [.env.example](.env.example). **Webhook:** set `N8N_WEBHOOK_URL_SUBMIT_REPORT`, `N8N_WEBHOOK_URL_ACKNOWLEDGE_TASK`, `N8N_WEBHOOK_URL_COMPLETE_TASK`. **Required:** Supabase `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (or `SUPABASE_ANON_KEY`). Optional: `PHYSICIAN_ID`, `OVERDUE_HOURS`.

## Project layout

- `streamlit_app/` – Streamlit app; `api_client.py` calls n8n (writes) and Supabase (reads).
- `seed_demo_data.py` – Optional script to upsert sample reports, tasks, a communication, and an audit row into Supabase for demos (`python seed_demo_data.py` from project root; requires `.env` with Supabase credentials).
- `docs/supabase_schema.sql` – Table definitions for Supabase.
- `docs/n8n_workflow_1_submit_report.json`, `n8n_workflow_2_acknowledge_task.json`, `n8n_workflow_3_complete_task.json` – Three separate n8n workflows; `n8n_workflow_4_overdue_reminder_email.json` – scheduled email reminders for overdue tasks.
- `docs/n8n_webhook_contract.md` – Webhook request/response contract for n8n.
- `backend/` – Optional legacy FastAPI + in-memory/Postgres backend (not used by the HIMSS platform path).
