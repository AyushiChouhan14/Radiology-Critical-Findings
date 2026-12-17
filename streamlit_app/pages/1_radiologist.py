"""Radiologist view: submit report and mark critical."""
import io
import json
import logging
import re
import os
import streamlit as st

import requests
from api_client import create_report, list_reports, list_tasks

# Ollama API for auto-extraction from uploaded reports
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "120"))

# Match backend default; override via env if needed
DEFAULT_SENIOR_PHYSICIAN_ID = os.environ.get("DEFAULT_SENIOR_PHYSICIAN_ID", "physician-senior-1")

# Keywords used to suggest possible critical findings when a report file is uploaded
CRITICAL_KEYWORDS = [
    "hemorrhage", "stroke", "embolism", "pneumothorax", "rupture",
    "malignancy", "fracture", "critical",
]


def _has_critical_keywords(text: str) -> bool:
    """True if any CRITICAL_KEYWORDS appears in text (case-insensitive)."""
    if not text or not text.strip():
        return False
    lower = text.lower()
    return any(kw in lower for kw in CRITICAL_KEYWORDS)


def _read_uploaded_file_content(uploaded_file) -> tuple[str | None, str | None]:
    """Extract text from uploaded PDF, TXT, or DOCX for preview and payload.
    Returns (content, error_message). content is None on error, '' when no text extracted; error_message is set on exception."""
    if uploaded_file is None:
        return None, None
    try:
        name = (uploaded_file.name or "").lower()
        if name.endswith(".txt"):
            out = uploaded_file.read().decode("utf-8", errors="replace")
            return out, None
        if name.endswith(".pdf"):
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(uploaded_file.read()))
            out = "\n".join((p.extract_text() or "") for p in reader.pages)
            return out, None
        if name.endswith(".docx"):
            from docx import Document
            doc = Document(io.BytesIO(uploaded_file.read()))
            out = "\n".join(p.text for p in doc.paragraphs)
            return out, None
    except Exception as e:
        msg = str(e) or type(e).__name__
        logging.exception("Failed to extract text from uploaded file %s", getattr(uploaded_file, "name", "?"))
        return None, msg
    return None, None


def _extract_first_json_object(text: str) -> str | None:
    """Find the first {...} block in text (brace-balanced), ignoring any leading thinking/explanation."""
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return None


def _extract_fields_via_ollama(report_text: str) -> dict | None:
    """Call local Ollama API to extract structured fields from report text.
    Returns dict with keys patient_id, patient_name, findings, conclusion, critical, or None on failure."""
    if not report_text or not report_text.strip():
        return None
    print("report_text (first 200 chars):", (report_text or "")[:200])
    prompt = f"""
Extract structured data from the following radiology report.

Return ONLY valid JSON.

Format:
{{
  "patient_id": "",
  "patient_name": "",
  "findings": "",
  "conclusion": "",
  "critical": false
}}

Rules:
- Do not include explanations
- Do not include markdown
- Only output JSON

Report:
{report_text}
"""
    try:
        r = requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=OLLAMA_TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
        raw = (data.get("response") or "").strip()
        print("Ollama raw response:", raw[:500] if len(raw) > 500 else raw)
        if not raw:
            return None
        # Ollama/LLM may wrap JSON in ```json ... ```
        if "```" in raw:
            match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw)
            if match:
                raw = match.group(1).strip()
        # Extract first {...} block to ignore any "thinking" or explanation text
        json_str = _extract_first_json_object(raw)
        if not json_str:
            return {}
        try:
            parsed = json.loads(json_str)
        except (json.JSONDecodeError, TypeError):
            return {}
        print("Parsed JSON:", parsed)
        if not isinstance(parsed, dict):
            return {}
        # Normalize critical to bool
        critical = parsed.get("critical")
        if isinstance(critical, str):
            critical = critical.strip().lower() in ("true", "1", "yes")
        elif not isinstance(critical, bool):
            critical = False
        return {
            "patient_id": str(parsed.get("patient_id") or "").strip() or None,
            "patient_name": str(parsed.get("patient_name") or "").strip() or None,
            "findings": str(parsed.get("findings") or "").strip() or "",
            "conclusion": str(parsed.get("conclusion") or "").strip() or "",
            "critical": critical,
        }
    except Exception as e:
        logging.exception("Ollama extraction failed: %s", e)
        return None


def _is_non_empty_extraction(extracted: dict) -> bool:
    """True if extraction has at least one non-empty field."""
    if not extracted or not isinstance(extracted, dict):
        return False
    return bool(
        (extracted.get("patient_id") or "").strip()
        or (extracted.get("patient_name") or "").strip()
        or (extracted.get("findings") or "").strip()
        or (extracted.get("conclusion") or "").strip()
    )


def _probe_ollama_reachable() -> bool:
    """Lightweight check whether Ollama is listening (does not run the model)."""
    try:
        base = OLLAMA_URL.rsplit("/api/", 1)[0]
        r = requests.get(f"{base}/api/tags", timeout=2)
        return r.status_code == 200
    except Exception:
        return False


def _reports_today_count(reports: list) -> int:
    from datetime import date, datetime

    today = date.today()
    n = 0
    for r in reports:
        issued = r.get("issued") or ""
        if not issued:
            continue
        try:
            d = datetime.fromisoformat(issued.replace("Z", "+00:00")).date()
            if d == today:
                n += 1
        except Exception:
            pass
    return n


def _sidebar_radiologist_banner():
    st.sidebar.markdown(
        '<div style="background:linear-gradient(90deg,#1e3a5f 0%,#2563eb 100%);padding:14px 16px;border-radius:8px;margin-bottom:12px;">'
        '<span style="color:#fff;font-size:1.05rem;font-weight:600;">Radiologist</span>'
        '<div style="color:#dbeafe;font-size:0.8rem;margin-top:4px;">Submit reports &amp; critical findings</div></div>',
        unsafe_allow_html=True,
    )


def _init_rad_form_session():
    """Initialize session state keys used for prefilled form values."""
    defaults = {"rad_patient_id": "", "rad_patient_name": "", "rad_findings": "", "rad_conclusion": "", "rad_critical": False}
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


st.set_page_config(page_title="Radiologist", page_icon="🩺", layout="wide")
_sidebar_radiologist_banner()
st.title("Radiologist – Submit Report")

_init_rad_form_session()

if "ollama_available" not in st.session_state:
    st.session_state["ollama_available"] = _probe_ollama_reachable()
if not st.session_state["ollama_available"]:
    st.warning(
        "Local AI (Ollama) is not reachable. Uploads will not auto-fill fields—you can still enter everything manually."
    )

try:
    with st.spinner("Loading statistics..."):
        _metrics_reports = list_reports()
except Exception as e:
    st.error(f"Could not load statistics: {e}")
    _metrics_reports = []

st.metric("Reports submitted today", str(_reports_today_count(_metrics_reports)))
st.markdown("---")

st.info(
    "**AI-assisted extraction:** When you upload a report file (PDF, TXT, or DOCX), a local Ollama model can "
    "suggest patient identifiers, findings, conclusion, and criticality. Always review and edit before submitting—"
    "the radiologist remains responsible for the final record."
)

with st.form("report_form"):
    st.markdown("**Optional: upload a report file** (PDF, TXT, or DOCX). If uploaded, AI will try to prefill the fields below.")
    uploaded_file = st.file_uploader(
        "Upload report",
        type=["pdf", "txt", "docx"],
        key="rad_report_upload",
    )
    critical_suggested = False
    if uploaded_file is None:
        if "rad_last_ollama_file" in st.session_state:
            del st.session_state["rad_last_ollama_file"]
        if "rad_ollama_error" in st.session_state:
            del st.session_state["rad_ollama_error"]
        for _k in ("rad_preview_raw", "rad_preview_ai"):
            if _k in st.session_state:
                del st.session_state[_k]
    if uploaded_file is not None:
        text, extract_error = _read_uploaded_file_content(uploaded_file)
        extracted = None
        if text:
            st.session_state["rad_preview_raw"] = text
            critical_suggested = _has_critical_keywords(text)
            # Run Ollama extraction once per file; prefill form from result
            last_file = st.session_state.get("rad_last_ollama_file")
            if last_file != uploaded_file.name:
                with st.spinner("Extracting fields with AI…"):
                    extracted = _extract_fields_via_ollama(text)
            if extracted and _is_non_empty_extraction(extracted):
                st.session_state["rad_last_ollama_file"] = uploaded_file.name
                pid = extracted.get("patient_id") or ""
                pname = extracted.get("patient_name") or ""
                find = extracted.get("findings") or ""
                concl = extracted.get("conclusion") or ""
                crit = extracted.get("critical", False)
                st.session_state["rad_patient_id"] = pid
                st.session_state["rad_patient_name"] = pname
                st.session_state["rad_findings"] = find
                st.session_state["rad_conclusion"] = concl
                st.session_state["rad_critical"] = crit
                st.session_state["rad_form_patient_id"] = pid
                st.session_state["rad_form_patient_name"] = pname
                st.session_state["rad_form_findings"] = find
                st.session_state["rad_form_conclusion"] = concl
                st.session_state["rad_form_critical"] = crit
                st.session_state["rad_ollama_error"] = None
                st.session_state["rad_preview_ai"] = {
                    "patient_id": pid,
                    "patient_name": pname,
                    "findings": find,
                    "conclusion": concl,
                    "critical": crit,
                }
            elif last_file != uploaded_file.name:
                st.session_state["rad_last_ollama_file"] = uploaded_file.name
                st.session_state["rad_ollama_error"] = True
                if "rad_preview_ai" in st.session_state:
                    del st.session_state["rad_preview_ai"]
        if text:
            with st.expander("Preview: " + uploaded_file.name, expanded=True):
                st.text_area("File content preview", value=text, height=120, disabled=True, key="rad_upload_preview")
        elif extract_error:
            st.error(f"Could not extract text: **{extract_error}** — Filename will still be sent with the report.")
        elif text is not None:
            st.caption("No text could be extracted (e.g. image-only PDF). Filename will still be sent with the report.")
        else:
            st.caption("Unsupported file type. Filename will still be sent with the report.")

    if st.session_state.get("rad_preview_raw"):
        with st.expander("Raw text extracted from file", expanded=False):
            _raw = st.session_state["rad_preview_raw"]
            st.text_area(
                "Extracted text (preview)",
                value=_raw[:12000] + ("…" if len(_raw) > 12000 else ""),
                height=180,
                disabled=True,
                key="rad_raw_text_display",
            )
    if st.session_state.get("rad_preview_ai"):
        with st.expander("AI extracted fields", expanded=False):
            _ai = st.session_state["rad_preview_ai"]
            st.dataframe(
                {"Field": list(_ai.keys()), "Value": [str(v) for v in _ai.values()]},
                use_container_width=True,
                hide_index=True,
            )
            st.caption("Structured JSON")
            st.json(_ai)

    if st.session_state.get("rad_ollama_error"):
        st.warning("AI extraction failed. Please fill manually.")

    st.markdown("---")
    patient_id = st.text_input("Patient ID (optional)", value=st.session_state["rad_patient_id"], key="rad_form_patient_id")
    patient_name = st.text_input("Patient name (optional)", value=st.session_state["rad_patient_name"], key="rad_form_patient_name")
    findings = st.text_area("Findings (optional)", value=st.session_state["rad_findings"], height=100, key="rad_form_findings")
    conclusion = st.text_area("Conclusion / Findings", value=st.session_state["rad_conclusion"], height=150, key="rad_form_conclusion")
    st.markdown("---")
    critical = st.checkbox(
        "**Mark as Critical** — Escalate to ordering physician and create closed-loop task",
        value=st.session_state["rad_critical"] or critical_suggested,
        help="Check this box when the finding requires immediate physician acknowledgment.",
        key="rad_form_critical",
    )
    if critical_suggested and not st.session_state.get("rad_ollama_error"):
        st.warning("Potential critical finding detected in uploaded report.")
    st.markdown("---")
    ordering_physician_id = st.text_input("Ordering physician ID (optional, default used if empty)", placeholder="e.g. physician-1", key="rad_form_ordering_physician")
    submitted = st.form_submit_button("Submit report")

if submitted:
    if not conclusion.strip():
        st.error("Please enter a conclusion.")
    else:
        attachment_filename = None
        attachment_content = None
        if uploaded_file is not None:
            attachment_filename = uploaded_file.name
            uploaded_file.seek(0)
            attachment_content, _ = _read_uploaded_file_content(uploaded_file)
        with st.spinner("Submitting report…"):
            result = create_report(
                patient_id=patient_id or None,
                patient_name=patient_name or None,
                conclusion=conclusion.strip(),
                critical=critical,
                ordering_physician_id=ordering_physician_id.strip() or None,
                attachment_filename=attachment_filename,
                attachment_content=attachment_content,
            )
        if result.get("ok") is False:
            if result.get("code") == 409:
                st.info("Active escalation already exists.")
            else:
                st.error(result.get("error", "Submission failed. Please try again."))
        else:
            report_id = result.get("report_id") or result.get("id") or "N/A"
            st.success(f"Report created: **{report_id}**. " + ("Escalation created." if critical else ""))

st.subheader("Recent reports")

filter_critical = st.radio("Filter by", ["All", "Critical Only"], horizontal=True, key="rad_filter_critical")
filter_status = st.selectbox(
    "Filter by status",
    ["All", "Pending", "Accepted", "Completed", "Escalated"],
    key="rad_filter_status",
)

def _tasks_for_report(report_id, all_tasks):
    ref = f"DiagnosticReport/{report_id}"
    return [t for t in all_tasks if (t.get("focus") or {}).get("reference") == ref]

def _format_ts(ts):
    if not ts:
        return "—"
    s = str(ts)
    return s[:19] if len(s) >= 19 else s

def _escalation_state(tasks):
    if not tasks:
        return "No task"
    if any(t.get("status") in ("requested", "accepted") for t in tasks):
        return "Active"
    if any(t.get("status") == "completed" for t in tasks):
        return "Completed"
    if any(t.get("status") == "escalated" for t in tasks):
        return "Escalated"
    return "No task"

def _is_senior_task(task):
    owner_ref = (task.get("owner") or {}).get("reference") or ""
    return DEFAULT_SENIOR_PHYSICIAN_ID in owner_ref

try:
    with st.spinner("Loading reports…"):
        reports = list_reports()
        all_tasks = list_tasks() if reports else []
except Exception as e:
    st.error(f"Could not load data: {e}")
    reports = []
    all_tasks = []

# Sort reports by newest first (issued descending)
reports = sorted(reports, key=lambda x: x.get("issued") or "", reverse=True)

# Precompute tasks per report once (performance)
report_tasks = {}
if reports:
    for r in reports:
        rid = r.get("id")
        if rid:
            report_tasks[rid] = _tasks_for_report(rid, all_tasks)

if reports:
    if filter_critical == "Critical Only":
        reports = [r for r in reports if r.get("critical")]
    if filter_status != "All":
        if filter_status == "Pending":
            reports = [r for r in reports if any(t.get("status") == "requested" for t in report_tasks.get(r.get("id"), []))]
        elif filter_status == "Accepted":
            reports = [r for r in reports if any(t.get("status") == "accepted" for t in report_tasks.get(r.get("id"), []))]
        elif filter_status == "Completed":
            reports = [r for r in reports if any(t.get("status") == "completed" for t in report_tasks.get(r.get("id"), []))]
        elif filter_status == "Escalated":
            reports = [r for r in reports if any(t.get("status") == "escalated" for t in report_tasks.get(r.get("id"), []))]

if not reports:
    st.caption("No reports yet." if (filter_critical == "All" and filter_status == "All") else "No reports match the filters.")
else:
    for r in reports[:20]:
        rid = r.get("id", "N/A")
        conclusion_preview = (r.get("conclusion") or "")[:80]
        conclusion_full = r.get("conclusion") or ""
        is_critical = r.get("critical", False)
        created = _format_ts(r.get("issued"))
        ordering_physician = r.get("ordering_physician_id") or "—"
        tasks = report_tasks.get(rid, [])
        esc_state = _escalation_state(tasks)

        st.caption(conclusion_preview + ("..." if len(conclusion_full) > 80 else ""))

        expander_label = f"Report {rid} — {created} — {esc_state}"
        if is_critical:
            expander_label += " — Critical"
        with st.expander(expander_label):
            st.caption(f"created: {created}  |  ordering physician ID: {ordering_physician}")
            if is_critical:
                st.warning("Critical")
            else:
                st.caption("Not critical")
            st.caption(f"escalation state: **{esc_state}**")
            st.markdown("---")
            st.markdown("**Full conclusion**")
            st.markdown(conclusion_full or "—")
            st.markdown("---")
            if not tasks:
                st.caption("No escalation task created.")
            else:
                for t in tasks:
                    status = t.get("status", "")
                    overdue = t.get("overdue", False)
                    is_senior = _is_senior_task(t)
                    task_label = "Senior escalation task" if is_senior else "Primary task"
                    owner_ref = (t.get("owner") or {}).get("reference") or (t.get("owner") or {}).get("display") or "—"
                    st.markdown(f"**{task_label}**  |  owner: {owner_ref}")
                    if status == "requested":
                        st.warning(f"status: {status}")
                    elif status == "accepted":
                        st.info(f"status: {status}")
                    elif status == "completed":
                        st.success(f"status: {status}")
                    elif status == "escalated":
                        st.error(f"status: {status}")
                    else:
                        st.caption(f"status: {status}")
                    if overdue:
                        st.error("⚠️ Overdue")
                    accepted_at = _format_ts(t.get("accepted_at"))
                    completed_at = _format_ts(t.get("completed_at"))
                    escalated_at = _format_ts(t.get("escalated_at"))
                    st.caption(f"accepted_at: {accepted_at}  |  completed_at: {completed_at}  |  escalated_at: {escalated_at}")
        st.markdown("---")
