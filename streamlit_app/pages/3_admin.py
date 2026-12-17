"""Admin view: all tasks and reports, audit."""
import streamlit as st

from api_client import list_tasks, list_reports, list_communications, list_audit_log


def _sidebar_admin_banner():
    st.sidebar.markdown(
        '<div style="background:linear-gradient(90deg,#7c2d12 0%,#ea580c 100%);padding:14px 16px;border-radius:8px;margin-bottom:12px;">'
        '<span style="color:#fff;font-size:1.05rem;font-weight:600;">Admin</span>'
        '<div style="color:#ffedd5;font-size:0.8rem;margin-top:4px;">Queue &amp; audit oversight</div></div>',
        unsafe_allow_html=True,
    )


st.set_page_config(page_title="Admin", page_icon="📋", layout="wide")
_sidebar_admin_banner()
st.title("Admin – Queue & Audit")

try:
    with st.spinner("Loading dashboard data…"):
        _dash_reports = list_reports()
        _dash_tasks = list_tasks()
except Exception as e:
    st.error(f"Could not load dashboard metrics: {e}")
    _dash_reports = []
    _dash_tasks = []

total_reports = len(_dash_reports)
critical_findings = len([r for r in _dash_reports if r.get("critical")])
pending_tasks_ct = len([t for t in _dash_tasks if (t.get("status") or "").lower() in ("requested", "accepted")])

a1, a2, a3 = st.columns(3)
with a1:
    st.metric("Total reports", str(total_reports))
with a2:
    st.metric("Critical findings", str(critical_findings))
with a3:
    st.metric("Pending tasks", str(pending_tasks_ct))

st.markdown("---")


def _fmt_ts(ts):
    if not ts:
        return "—"
    s = str(ts)
    return s[:19] if len(s) >= 19 else s


def _tasks_for_report(report_id, all_tasks):
    ref = f"DiagnosticReport/{report_id}"
    return [t for t in all_tasks if (t.get("focus") or {}).get("reference") == ref]


def _escalation_state(tasks):
    if not tasks:
        return "none"
    if any(t.get("status") in ("requested", "accepted") for t in tasks):
        return "active"
    if any(t.get("status") == "completed" for t in tasks):
        return "completed"
    if any(t.get("status") == "escalated" for t in tasks):
        return "escalated"
    return "none"


def _ack_state(tasks):
    if not tasks:
        return "—"
    if any(t.get("status") == "completed" for t in tasks):
        return "Acknowledged"
    if any(t.get("status") in ("requested", "accepted") for t in tasks):
        return "Pending"
    if all(t.get("status") == "escalated" for t in tasks):
        return "Escalated"
    return "—"


def _parse_original_task_id(desc):
    if not desc or "Escalated from task " not in desc:
        return None
    try:
        start = desc.index("Escalated from task ") + len("Escalated from task ")
        end = desc.index(":", start) if ":" in desc[start:] else len(desc)
        return desc[start:end].strip()
    except Exception:
        return None


tab_reports, tab_tasks, tab_comm, tab_audit = st.tabs(["Reports", "Tasks", "Communications", "Audit log"])

with tab_reports:
    try:
        with st.spinner("Loading reports…"):
            reports = list_reports()
        reports = sorted(reports, key=lambda x: x.get("issued") or "", reverse=True)
        all_tasks_reports = list_tasks() if reports else []
        if not reports:
            st.caption("No reports.")
        else:
            for r in reports:
                rid = r.get("id")
                is_critical = r.get("critical", False)
                created = _fmt_ts(r.get("issued"))
                tasks_r = _tasks_for_report(rid, all_tasks_reports)
                esc_state = _escalation_state(tasks_r)
                ack_state = _ack_state(tasks_r)
                linked_status = "; ".join(t.get("status", "") for t in tasks_r) if tasks_r else None

                with st.container():
                    st.markdown(f"**Report {rid}**")
                    if is_critical:
                        st.warning("Critical")
                    else:
                        st.caption("Not critical")
                    st.caption(f"created: {created}")
                    if not tasks_r:
                        st.caption("No task created.")
                    else:
                        st.caption(f"linked task status: {linked_status}  |  escalation state: {esc_state}  |  acknowledgment: {ack_state}")
                    st.caption((r.get("conclusion") or "")[:200])
                    st.markdown("---")
    except Exception as e:
        st.error(str(e))

with tab_tasks:
    status_filter = st.selectbox(
        "Task status",
        ["all", "requested", "accepted", "completed", "escalated"],
        key="admin_status",
    )
    try:
        with st.spinner("Loading tasks…"):
            status_param = None if status_filter == "all" else status_filter
            tasks = list_tasks(status=status_param)
        tasks = sorted(tasks, key=lambda x: x.get("authoredOn") or "", reverse=True)
        if not tasks:
            st.caption("No tasks.")
        else:
            for t in tasks:
                tid = t.get("id")
                owner_ref = (t.get("owner") or {}).get("reference") or ""
                owner_disp = (t.get("owner") or {}).get("display") or ""
                owner_id = owner_disp or owner_ref.replace("Practitioner/", "") or "—"
                status = t.get("status", "")
                authored = _fmt_ts(t.get("authoredOn"))
                accepted = _fmt_ts(t.get("accepted_at"))
                completed_at = _fmt_ts(t.get("completed_at"))
                escalated_at = _fmt_ts(t.get("escalated_at"))
                overdue = t.get("overdue", False)
                orig_id = _parse_original_task_id(t.get("description") or "")
                task_type = "Senior escalation task" if orig_id else "Primary task"

                with st.container():
                    st.markdown(f"**Task {tid}** — **{task_type}**")
                    st.caption(f"owner: {owner_id}  |  authoredOn: {authored}  |  accepted_at: {accepted}  |  completed_at: {completed_at}  |  escalated_at: {escalated_at}")
                    if orig_id:
                        st.caption(f"original task (senior escalation): {orig_id}")
                    if status == "requested":
                        st.warning("requested")
                    elif status == "accepted":
                        st.info("accepted")
                    elif status == "completed":
                        st.success("completed")
                    elif status == "escalated":
                        st.error("escalated")
                    if overdue:
                        st.error("⚠️ Overdue")
                    out = t.get("output") or []
                    if out:
                        st.caption("Acknowledgment: " + (out[0].get("valueString") or ""))
                    st.markdown("---")
    except Exception as e:
        st.error(str(e))

with tab_comm:
    try:
        with st.spinner("Loading communications…"):
            comms = list_communications()
        comms = sorted(comms, key=lambda x: x.get("sent") or "", reverse=True)
        if not comms:
            st.caption("No communications.")
        else:
            for c in comms:
                cid = c.get("id")
                sent = _fmt_ts(c.get("sent"))
                payload_list = c.get("payload") or [{}]
                msg_full = (payload_list[0].get("contentString") or "") if payload_list else ""
                recip_list = c.get("recipient") or []
                recip = "—"
                if recip_list:
                    r0 = recip_list[0] if isinstance(recip_list[0], dict) else {}
                    recip = r0.get("display") or r0.get("reference") or "—"
                about_refs = c.get("about") or []
                linked_task_id = None
                for ref in about_refs:
                    r = ref if isinstance(ref, dict) else {}
                    ref_val = r.get("reference") or ""
                    if ref_val.startswith("Task/"):
                        linked_task_id = ref_val.replace("Task/", "")
                        break
                level = "senior" if "Escalated from task" in msg_full else "primary"

                with st.container():
                    st.markdown(f"**Communication {cid}** — {sent}")
                    st.caption(f"recipient: {recip}  |  escalation level: {level}")
                    if c.get("delivery_status"):
                        st.caption(f"delivery_status: {c.get('delivery_status')}")
                    st.caption("Linked Task ID: **" + (linked_task_id or "—") + "**")
                    with st.expander("Message"):
                        st.markdown(msg_full or "—")
                    st.markdown("---")
    except Exception as e:
        st.error(str(e))

with tab_audit:
    try:
        with st.spinner("Loading audit log…"):
            audit_entries = list_audit_log(limit=100)
        if not audit_entries:
            st.caption("No audit log (or backend not using database).")
        else:
            for a in audit_entries:
                st.caption(f"{a.get('created_at')} | {a.get('action')} | {a.get('entity_type')} {a.get('entity_id')} | user: {a.get('user_id') or '—'}")
                if a.get("details"):
                    with st.expander("Details"):
                        st.json(a.get("details"))
    except Exception as e:
        st.caption("Audit log not available: " + str(e))
