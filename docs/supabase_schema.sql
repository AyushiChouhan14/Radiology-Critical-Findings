-- Supabase schema for Radiology Critical Findings (HIMSS platform).
-- Run this in Supabase SQL Editor to create tables. n8n workflow writes here; Streamlit reads.

-- Reports: one row per DiagnosticReport (payload = full FHIR-style report JSON).
CREATE TABLE IF NOT EXISTS reports (
  id TEXT PRIMARY KEY,
  payload JSONB NOT NULL,
  issued TEXT
);
CREATE INDEX IF NOT EXISTS idx_reports_issued ON reports (issued DESC);

-- Tasks: one row per escalation Task (payload = full FHIR-style task JSON).
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,
  payload JSONB NOT NULL,
  status TEXT,
  focus_reference TEXT,
  authored_on TEXT,
  last_modified TEXT
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks (status);
CREATE INDEX IF NOT EXISTS idx_tasks_focus ON tasks (focus_reference);
CREATE INDEX IF NOT EXISTS idx_tasks_last_modified ON tasks (last_modified DESC);

-- Communications: notification records (payload = full Communication JSON).
CREATE TABLE IF NOT EXISTS communications (
  id TEXT PRIMARY KEY,
  payload JSONB NOT NULL,
  sent TEXT,
  delivery_status TEXT DEFAULT 'pending'
);
CREATE INDEX IF NOT EXISTS idx_communications_sent ON communications (sent DESC);

-- Audit log: action history (optional).
CREATE TABLE IF NOT EXISTS audit_log (
  id BIGSERIAL PRIMARY KEY,
  action TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT,
  user_id TEXT,
  details JSONB,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_audit_log_created ON audit_log (created_at DESC);
