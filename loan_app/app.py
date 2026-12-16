"""Loan decision app. Run from the repository root:
    uv run streamlit run loan_app/app.py
"""
import sys
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import streamlit as st  # noqa: E402

from loan_app import store  # noqa: E402
from loan_app.common import NOTICE  # noqa: E402

st.set_page_config(page_title="Loan decisions", page_icon=":material/account_balance:",
                   layout="centered")
page = st.navigation([
    st.Page("screens/new_application.py", title="New application",
            icon=":material/note_add:", default=True),
    st.Page("screens/decision.py", title="Decision", icon=":material/gavel:"),
    st.Page("screens/applications.py", title="Applications", icon=":material/folder_open:"),
    st.Page("screens/overview.py", title="Lending overview", icon=":material/bar_chart:"),
])
# Keep the name when moving between pages, where Streamlit may drop input values.
if "officer" not in st.session_state:
    st.session_state["officer"] = st.session_state.get("officer_saved", "")
st.session_state["officer_saved"] = st.sidebar.text_input("Your name", key="officer", placeholder="Credit officer",
    help="Recorded with every application and decision.")
st.sidebar.caption(":material/cloud_done: Shared online records" if store.is_online()
                   else ":material/computer: Records on this computer")
st.caption(NOTICE)
try:
    page.run()
except store.RecordsUnavailable:
    st.error("We cannot reach the application records right now, so this action may not have "
             "been saved. Please wait a minute, then check Applications before trying again.")
