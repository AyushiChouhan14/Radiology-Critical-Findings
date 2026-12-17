# Streamlit UI – Radiology Critical Findings

UI for the HIMSS platform: **n8n webhooks** (report submit, task acknowledge/complete) and **Supabase** (read reports, tasks, communications, audit log). No Python backend required.

## Run

```bash
pip install -r requirements.txt
# Set n8n webhook URL(s) and Supabase credentials (see project root .env.example)
export N8N_WEBHOOK_URL_SUBMIT_REPORT=https://your-n8n.example.com/webhook/radiology-submit-report
export N8N_WEBHOOK_URL_ACKNOWLEDGE_TASK=https://your-n8n.example.com/webhook/radiology-acknowledge-task
export N8N_WEBHOOK_URL_COMPLETE_TASK=https://your-n8n.example.com/webhook/radiology-complete-task
export SUPABASE_URL=https://xxxx.supabase.co
export SUPABASE_SERVICE_ROLE_KEY=eyJ...
streamlit run app.py
```

Or from project root: `streamlit run streamlit_app/app.py`

Use the sidebar: **Radiologist**, **Physician**, **Admin**.
