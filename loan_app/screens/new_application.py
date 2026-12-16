import streamlit as st

from credit_engine.labels import (AMOUNT_MAX, AMOUNT_MIN, MODEL_INPUTS, OPTIONS, TERM_MAX,
                                  TERM_MIN)
from credit_engine.schema import FIELD_NAMES, check_application
from loan_app import store
from loan_app.common import PARTNERS, REGIONS, get_model, officer_name, source_records

SECTIONS = {
    "Loan": ["loan_amount_inr", "loan_duration_months", "loan_purpose",
             "other_debtors_guarantors"],
    "Finances": ["checking_account_status", "savings_balance", "credit_history",
                 "emi_pct_of_income", "other_loans_with", "existing_credits_count",
                 "property_owned"],
    "Work and home": ["employment_duration", "job_type", "housing",
                      "years_at_current_residence", "dependents_count", "has_phone"],
}


def load_demo():
    """Priya's record from the dataset. Consent is still asked for."""
    priya = source_records().loc["APP-PRIYA"]
    for f in MODEL_INPUTS:
        value = priya[f]
        st.session_state[f"f_{f}"] = value if isinstance(value, str) else int(value)
    st.session_state["f_name"] = priya["full_name"]
    st.session_state["f_partner"] = priya["lsp_source"]
    st.session_state["f_region"] = priya["region_tag"]


def ask(field, column):
    label, key = FIELD_NAMES[field], f"f_{field}"
    if field == "loan_amount_inr":
        return column.number_input(f"{label} (Rs)", AMOUNT_MIN, AMOUNT_MAX, value=None,
                                   step=5_000, key=key, placeholder="e.g. 150000",
                                   help="Between Rs 35,000 and Rs 25.79 lakh.")
    if field == "loan_duration_months":
        return column.number_input(f"{label} (months)", TERM_MIN, TERM_MAX, value=None,
                                   step=1, key=key, placeholder="e.g. 24",
                                   help=f"Between {TERM_MIN} and {TERM_MAX} months.")
    return column.selectbox(label, OPTIONS[field], index=None, key=key,
                            format_func=lambda v: v[0].upper() + v[1:],
                            placeholder="Choose")


st.title("New loan application")
st.button("Load demo applicant", on_click=load_demo, icon=":material/person:")

with st.form("application", border=False):
    st.subheader("Applicant")
    name = st.text_input("Full name", key="f_name")
    left, right = st.columns(2)
    partner = left.selectbox("Sourcing partner", list(PARTNERS), index=None, key="f_partner",
                             format_func=PARTNERS.get, placeholder="Choose")
    region = right.selectbox("Region", list(REGIONS), index=None, key="f_region",
                             format_func=REGIONS.get, placeholder="Choose")
    st.caption("Name, partner and region are for your records. They do not affect the "
               "assessment. We do not ask for age, gender, marital status or nationality.")
    answers = {}
    for title, fields in SECTIONS.items():
        st.subheader(title)
        columns = st.columns(2)
        for i, field in enumerate(fields):
            answers[field] = ask(field, columns[i % 2])
    st.divider()
    consent = st.checkbox("The applicant has agreed to a credit assessment using this "
                          "information", key="f_consent")
    submitted = st.form_submit_button("Get recommendation", type="primary")

if submitted:
    problems = []
    if not officer_name():
        problems.append("Your name: please enter it in the side panel")
    if not name.strip():
        problems.append("Full name: is missing")
    if partner is None:
        problems.append("Sourcing partner: is missing")
    if region is None:
        problems.append("Region: is missing")
    application, wrong = check_application(answers)
    problems += wrong
    if not consent:
        problems.append("Consent: the applicant must agree before we can assess them")
    if problems:
        st.error("Please check the following:\n" + "\n".join(f"- {p}" for p in problems))
    else:
        st.session_state["case_id"] = store.add_application(
            officer=officer_name(), applicant_name=name, consent=consent, partner=partner,
            region=region, application=application,
            assessment=get_model().assess(application))
        st.switch_page("screens/decision.py")
