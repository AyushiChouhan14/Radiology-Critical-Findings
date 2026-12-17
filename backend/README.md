# Radiology Critical Findings – Backend (Legacy / Optional)

**This backend is not used by the HIMSS platform.** The main architecture is **Streamlit → n8n webhook (writes) + Supabase (reads)**. See the project root [README.md](../README.md).

This FastAPI backend is kept for reference or local development with in-memory/Postgres storage. It exposes FHIR-style resources and custom escalation endpoints.

## Run (optional)

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

## Endpoints

- `POST /fhir/DiagnosticReport` – create report (body can include `critical: true`; escalation is auto-triggered)
- `GET /fhir/DiagnosticReport`, `GET /fhir/DiagnosticReport/{id}`
- `POST /custom/critical-findings` – trigger escalation for a report
- `GET /fhir/Task`, `GET /fhir/Task/{id}`, `PATCH /fhir/Task/{id}` – list, get, update (claim/complete)
- `GET /fhir/Communication`, `GET /fhir/Communication/{id}`
