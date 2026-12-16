"""One application: recommendation, reasons, officer decision, letter and history.
Used by both the Decision and the Applications screens."""
import streamlit as st

from credit_engine.schema import FIELD_NAMES
from loan_app import store
from loan_app.common import (OUTCOME, OUTCOME_DONE, PARTNERS, REGIONS, in_100, local_time,
                             officer_name, rupees)
from loan_app.letter import decision_letter


def show_case(app_id: str):
    app = store.get_application(app_id)
    if app is None:
        st.warning("This application could not be found.")
        return
    _recommendation(app)
    _decision(app)
    _details(app)


def _recommendation(app):
    a = app["answers"]
    st.subheader(app["applicant_name"])
    st.caption(f"Application {app['id']} · {rupees(a['loan_amount_inr'])} over "
               f"{a['loan_duration_months']} months · {a['loan_purpose']}")
    risk, limit = app["p_bad"], app["approval_limit"]
    text = f"**Recommendation: {OUTCOME[app['recommendation']]}**"
    if app["recommendation"] == "approve":
        st.success(text, icon=":material/check_circle:")
    else:
        st.error(text, icon=":material/cancel:")
    left, right = st.columns(2)
    left.metric("Repayment risk", in_100(risk, limit),
                help="Out of 100 past applicants with this level of risk, about how many "
                     "did not repay as agreed.")
    right.metric("Approval limit", in_100(limit),
                 help="Applications at or above this level are recommended for decline.")
    if app["reasons"]:
        st.markdown("**Main reasons**")
        st.markdown("\n".join(f"- {r}" for r in app["reasons"]))
    if app["needs_review"]:
        st.warning("Officer review needed: there is no single clear reason we could give "
                   "the customer. Please review this application yourself.",
                   icon=":material/person_search:")
    if app["officer_only"]:
        names = ", ".join(FIELD_NAMES[f].lower() for f in app["officer_only"])
        st.caption(f"For the officer only: these answers also raised the risk but are not "
                   f"quoted to customers: {names}.")


def _decision(app):
    st.divider()
    if not app["history"]:
        st.markdown("#### Your decision")
        _decision_form(app)
        return
    final = app["history"][-1]
    st.markdown(f"#### Final decision: {OUTCOME_DONE[final['decision']]}")
    st.caption(f"{final['officer']}, {local_time(final['decided_at'])}")
    if final["note"]:
        st.markdown("**Officer's explanation**")
        st.text(final["note"])
    st.download_button("Download customer letter", decision_letter(app),
                       file_name=f"{app['id']}-decision-letter.html", mime="text/html",
                       icon=":material/download:", on_click="ignore")
    with st.expander("Change this decision"):
        _decision_form(app)


def _decision_form(app):
    key, first = app["id"], not app["history"]
    choice = st.radio("Final decision", ["approve", "reject"], format_func=OUTCOME.get,
                      index=None, horizontal=True, key=f"choice_{key}")
    differs = choice is not None and choice != app["recommendation"]
    note = customer_reason = ""
    if differs or not first:
        note = st.text_area(
            "Why are you going against the recommendation?" if differs
            else "Why are you changing the decision?",
            key=f"note_{key}", help="Kept in the permanent record. Not shown to the customer.")
    if choice == "reject" and not app["reasons"]:
        customer_reason = st.text_input("Reason to give the customer", key=f"creason_{key}",
                                        help="Printed in the customer letter.")
    if st.button("Record decision", type="primary", disabled=choice is None,
                 key=f"record_{key}"):
        try:
            store.add_decision(key, officer=officer_name(), decision=choice, note=note,
                               customer_reason=customer_reason)
        except ValueError as problem:
            st.error(str(problem))
        else:
            st.rerun()


def _details(app):
    st.divider()
    with st.expander("Application details"):
        shown = {FIELD_NAMES[k]: v for k, v in app["answers"].items()}
        shown["Loan amount"] = rupees(app["answers"]["loan_amount_inr"])
        shown["Repayment period"] = f"{app['answers']['loan_duration_months']} months"
        shown["Sourcing partner"] = PARTNERS[app["partner"]]
        shown["Region"] = REGIONS[app["region"]]
        st.table({"Question": list(shown), "Answer": [str(v) for v in shown.values()]})
    with st.expander("History"):
        st.text(f"{local_time(app['created_at'])}: submitted by {app['officer']} with the "
                f"applicant's consent. Recommendation: {OUTCOME[app['recommendation']]}.")
        for h in app["history"]:
            note = f" Explanation: {h['note']}" if h["note"] else ""
            st.text(f"{local_time(h['decided_at'])}: {OUTCOME_DONE[h['decision']]} by "
                    f"{h['officer']}.{note}")
        st.caption(f"Assessment version {app['model_version']}, data version "
                   f"{app['dataset_version']}. Records cannot be edited or deleted.")
