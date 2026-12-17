"""Physician view: list my escalations and acknowledge."""
import streamlit as st
import os

from api_client import list_tasks, get_task, acknowledge_task, complete_task, get_report


def _sidebar_physician_banner():
    st.sidebar.markdown(
        '<div style="background:linear-gradient(90deg,#14532d 0%,#16a34a 100%);padding:14px 16px;border-radius:8px;margin-bottom:12px;">'
        '<span style="color:#fff;font-size:1.05rem;font-weight:600;">Physician</span>'
        '<div style="color:#dcfce7;font-size:0.8rem;margin-top:4px;">Acknowledge critical findings</div></div>',
        unsafe_allow_html=True,
    )


st.set_page_config(page_title="Physician", page_icon="👤", layout="wide")
_sidebar_physician_banner()
st.title("Physician – My escalations")

owner_id = st.text_input("My physician ID (filter tasks for this owner)", value=os.environ.get("PHYSICIAN_ID", "physician-1"))

try:
    with st.spinner("Loading tasks…"):
        status_param = None
        all_tasks_for_owner = list_tasks(owner=owner_id, status=None)
except Exception as e:
    st.error(f"Could not load tasks: {e}")
    all_tasks_for_owner = []

pending_count = len([t for t in all_tasks_for_owner if (t.get("status") or "").lower() in ("requested", "accepted")])
overdue_count = len([t for t in all_tasks_for_owner if t.get("overdue")])

m1, m2 = st.columns(2)
with m1:
    st.metric("Pending tasks", str(pending_count))
with m2:
    st.metric("Overdue tasks", str(overdue_count))

st.markdown("---")

col_f1, col_f2 = st.columns(2)
with col_f1:
    status_filter = st.selectbox(
        "Status filter",
        ["All", "Requested", "Accepted", "Completed", "Escalated"],
        index=0,
        key="phys_status_filter",
    )
with col_f2:
    show_only_overdue = st.checkbox("Show only overdue", value=False, key="phys_overdue_only")

def _fmt_ts(ts):
    if not ts:
        return "—"
    s = str(ts)
    return s[:19] if len(s) >= 19 else s

if status_filter == "All":
    tasks = list(all_tasks_for_owner)
else:
    sf = status_filter.lower()
    tasks = [t for t in all_tasks_for_owner if (t.get("status") or "").lower() == sf]

if show_only_overdue:
    tasks = [t for t in tasks if t.get("overdue")]

if not tasks:
    st.info("No tasks match the filter.")
else:
    for t in tasks:
        tid = t.get("id", "N/A")
        tstatus = t.get("status", "")
        desc = t.get("description", "")
        focus = (t.get("focus") or {}).get("reference") or ""
        report_id = focus.replace("DiagnosticReport/", "") if focus else None
        overdue = t.get("overdue", False)

        header = f"Task **{tid}** – {tstatus}"
        if overdue:
            header += " — ⚠️ Overdue"
        with st.expander(header):
            st.markdown("**Task metadata**")
            st.caption(f"status: **{tstatus}**  |  authoredOn: {_fmt_ts(t.get('authoredOn'))}  |  accepted_at: {_fmt_ts(t.get('accepted_at'))}  |  escalated_at: {_fmt_ts(t.get('escalated_at'))}")
            if overdue:
                st.warning("This task is overdue for acknowledgment.")
            st.markdown("---")
            st.markdown(desc or "No description")
            if tstatus == "escalated":
                st.info("Escalated to Senior Physician")
            if report_id:
                try:
                    rep = get_report(report_id)
                    if rep:
                        st.caption(f"Report: {rep.get('conclusion', '')[:200]}")
                except Exception as e:
                    st.error(f"Could not load report: {e}")
            st.markdown("---")
            if tstatus == "requested":
                if st.button("Accept", key=f"claim-{tid}"):
                    with st.spinner("Acknowledging task…"):
                        result = acknowledge_task(tid, accepted_by=owner_id)
                    if result.get("ok") is False:
                        st.error(result.get("error", "Could not acknowledge task."))
                    else:
                        st.success("Task accepted.")
                        st.rerun()
            elif tstatus == "accepted":
                ack_note = st.text_input("Acknowledgment note", key=f"ack-{tid}")
                if st.button("Complete", key=f"complete-{tid}"):
                    with st.spinner("Completing task…"):
                        result = complete_task(tid, output_value_string=ack_note or "Acknowledged.", completed_by=owner_id)
                    if result.get("ok") is False:
                        st.error(result.get("error", "Could not complete task."))
                    else:
                        st.success("Task completed.")
                        st.rerun()
            elif tstatus == "completed":
                out = t.get("output") or []
                if out:
                    st.caption("Output: " + (out[0].get("valueString") or ""))
                st.success("This task is already completed.")
