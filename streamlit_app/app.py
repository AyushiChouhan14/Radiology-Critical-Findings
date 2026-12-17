"""Radiology Critical Findings Escalation – Streamlit app entry.
Run from project root: streamlit run streamlit_app/app.py"""
import os
import sys

from dotenv import load_dotenv

# Load .env from project root so it works when run as "streamlit run app.py" from streamlit_app/ or from root
_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(_root, ".env"))

import streamlit as st

# set_page_config must be the first Streamlit command
st.set_page_config(
    page_title="Radiology Critical Findings",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Ensure run-from-root: add streamlit_app dir to path for page imports
_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)

# --- Landing page ---
st.title("Radiology Critical Findings Notification System")

st.markdown(
    "Streamlines critical radiology results from dictation to physician acknowledgment—with optional AI-assisted extraction, "
    "workflow automation, and full audit visibility for compliance."
)

st.markdown("##### End-to-end flow")
flow = st.columns([1, 0.12, 1, 0.12, 1, 0.12, 1, 0.12, 1])
with flow[0]:
    st.success("**Radiologist** — submit & classify findings")
with flow[1]:
    st.markdown("### →")
with flow[2]:
    st.info("**AI extraction** — optional upload parsing")
with flow[3]:
    st.markdown("### →")
with flow[4]:
    st.info("**n8n workflow** — automate storage & tasks")
with flow[5]:
    st.markdown("### →")
with flow[6]:
    st.success("**Physician** — acknowledge & close the loop")
with flow[7]:
    st.markdown("### →")
with flow[8]:
    st.warning("**Admin** — oversight & audit")

st.markdown("---")
st.subheader("How to use")

col_r, col_p, col_a = st.columns(3)
with col_r:
    st.markdown("**Radiologist**")
    st.markdown(
        """
        - Submit finalized reports and mark findings as **critical** when immediate follow-up is required.
        - Optionally upload PDF/TXT/DOCX so local AI can suggest structured fields before submission.
        - Track recent submissions and linked escalation status from the same view.
        """
    )
with col_p:
    st.markdown("**Physician**")
    st.markdown(
        """
        - Enter your **physician ID** to filter tasks assigned to you.
        - **Accept** open tasks, then **Complete** with an acknowledgment note to close the loop.
        - Use the overdue filter to prioritize time-sensitive items.
        """
    )
with col_a:
    st.markdown("**Admin**")
    st.markdown(
        """
        - Review **reports**, **tasks**, **communications**, and **audit log** across the organization.
        - Use tabs to verify escalation state and operational health.
        - Ideal for compliance and operational oversight during critical-finding workflows.
        """
    )

st.markdown("---")
st.info(
    "**Configuration:** Set `N8N_WEBHOOK_URL_SUBMIT_REPORT`, `N8N_WEBHOOK_URL_ACKNOWLEDGE_TASK`, "
    "`N8N_WEBHOOK_URL_COMPLETE_TASK`, `SUPABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY` (or `SUPABASE_ANON_KEY`) "
    "before running workflows. Use the sidebar to open Radiologist, Physician, and Admin pages."
)
