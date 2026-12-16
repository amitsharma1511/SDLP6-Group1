import streamlit as st

from loan_app.case_view import show_case

st.title("Decision")
if "case_id" in st.session_state:
    show_case(st.session_state["case_id"])
else:
    st.info("Submit a new application, or open an existing one from Applications.")
    st.page_link("screens/new_application.py", label="New application",
                 icon=":material/note_add:")
