import pandas as pd
import streamlit as st

from loan_app import store
from loan_app.case_view import show_case
from loan_app.common import (OUTCOME, OUTCOME_DONE, PARTNERS, REGIONS, in_100, local_time,
                             rupees)

st.title("Applications")
apps = store.list_applications()
if not apps:
    st.info("No applications yet.")
    st.page_link("screens/new_application.py", label="New application",
                 icon=":material/note_add:")
    st.stop()


def status(app):
    return OUTCOME_DONE[app["final"]["decision"]] if app["final"] else "Awaiting decision"


left, right = st.columns([2, 1])
query = left.text_input("Search", placeholder="Name, application number or officer",
                        key="search").strip().lower()
wanted = right.selectbox("Status", ["All", "Awaiting decision", "Approved", "Declined"],
                         key="status")
shown = [a for a in apps
         if wanted in ("All", status(a))
         and query in " ".join([a["id"], a["applicant_name"], a["officer"],
                                a["final"]["officer"] if a["final"] else ""]).lower()]

table = pd.DataFrame([{
    "Application": a["id"], "Applicant": a["applicant_name"],
    "Amount": rupees(a["answers"]["loan_amount_inr"]), "Status": status(a),
    "Recommendation": OUTCOME[a["recommendation"]],
    "Officer": a["final"]["officer"] if a["final"] else a["officer"],
    "Submitted": local_time(a["created_at"])} for a in shown])
st.caption(f"{len(shown)} of {len(apps)} applications")
if not shown:
    st.info("No applications match.")
    st.stop()
st.dataframe(table, hide_index=True)


def safe(text):
    """Stop spreadsheet programs from running typed text as a formula."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


export = pd.DataFrame([{
    "application": a["id"], "submitted": a["created_at"],
    "applicant": safe(a["applicant_name"]), "submitted_by": safe(a["officer"]),
    "partner": PARTNERS[a["partner"]], "region": REGIONS[a["region"]],
    "amount_rs": a["answers"]["loan_amount_inr"],
    "months": a["answers"]["loan_duration_months"], "purpose": a["answers"]["loan_purpose"],
    "repayment_risk": in_100(a["p_bad"], a["approval_limit"]),
    "approval_limit": in_100(a["approval_limit"]),
    "recommendation": OUTCOME[a["recommendation"]], "status": status(a),
    "decided_by": safe(a["final"]["officer"]) if a["final"] else "",
    "decided": a["final"]["decided_at"] if a["final"] else "",
    "explanation": safe(a["final"]["note"]) if a["final"] else "",
    "reasons_given": " ".join(a["final"]["customer_reasons"]) if a["final"] else "",
    "assessment_version": a["model_version"]} for a in shown])
st.download_button("Export this list", export.to_csv(index=False), "applications.csv",
                   "text/csv", icon=":material/download:", on_click="ignore")

st.divider()
names = {a["id"]: f"{a['id']} · {a['applicant_name']}" for a in shown}
opened = st.selectbox("Open an application", list(names), index=None,
                      format_func=names.get, placeholder="Choose", key="open_case")
if opened:
    show_case(opened)
