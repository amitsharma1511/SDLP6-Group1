import sqlite3
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from credit_engine.schema import LoanApplication
from loan_app import store
from loan_app.common import in_100, rupees
from loan_app.letter import decision_letter


pytestmark = pytest.mark.usefixtures("database")


def test_consent_is_required(model, priya):
    app = LoanApplication(**priya)
    with pytest.raises(ValueError, match="consent"):
        store.add_application(officer="A", applicant_name="B", consent=False,
                              partner="LSP_A", region="urban", application=app,
                              assessment=model.assess(app))
    assert store.list_applications() == []


def test_override_needs_an_explanation(saved):
    app_id = saved()
    with pytest.raises(ValueError, match="explain"):
        store.add_decision(app_id, officer="Asha", decision="approve")
    store.add_decision(app_id, officer="Asha", decision="approve",
                       note="Salary slips show a stable income.")
    assert store.list_applications()[0]["final"]["decision"] == "approve"


def test_changing_a_decision_keeps_both_and_needs_an_explanation(saved):
    app_id = saved()
    store.add_decision(app_id, officer="Asha", decision="reject")
    with pytest.raises(ValueError, match="explain"):
        store.add_decision(app_id, officer="Ravi", decision="reject")
    store.add_decision(app_id, officer="Ravi", decision="approve",
                       note="Guarantor added after review.")
    assert [h["decision"] for h in store.get_application(app_id)["history"]] == [
        "reject", "approve"]


def test_decline_against_recommendation_needs_a_customer_reason(saved):
    app_id = saved(checking_account_status="Rs 28,000 or more, or salary account for 1+ year",
                   credit_history="all loans at this lender repaid on time", housing="owned")
    assert store.get_application(app_id)["recommendation"] == "approve"
    note = "Documents did not match the application."
    with pytest.raises(ValueError, match="customer"):
        store.add_decision(app_id, officer="Asha", decision="reject", note=note)
    store.add_decision(app_id, officer="Asha", decision="reject", note=note,
                       customer_reason="We could not verify your documents.")
    letter = decision_letter(store.get_application(app_id))
    assert "We could not verify your documents." in letter and note not in letter


@pytest.mark.parametrize("sql", [
    "UPDATE applications SET p_bad = 0", "DELETE FROM applications",
    "UPDATE decisions SET decision = 'approve'", "DELETE FROM decisions"])
def test_records_cannot_be_changed(saved, sql):
    store.add_decision(saved(), officer="Asha", decision="reject")
    with store._connect() as db, pytest.raises(
            (sqlite3.IntegrityError, psycopg.errors.RaiseException), match="cannot be changed"):
        db.execute(sql)


def test_letter_escapes_typed_text(model, priya):
    app = LoanApplication(**priya)
    app_id = store.add_application(
        officer="Asha", applicant_name="<script>alert(1)</script>", consent=True,
        partner="LSP_A", region="urban", application=app, assessment=model.assess(app))
    store.add_decision(app_id, officer="Asha", decision="reject")
    assert "<script>" not in decision_letter(store.get_application(app_id))


def test_formatting():
    assert [rupees(n) for n in (500, 35000, 150000, 12500000)] == [
        "Rs 500", "Rs 35,000", "Rs 1,50,000", "Rs 1,25,00,000"]
    assert in_100(0.231, 0.17) == "23 in 100"
    assert in_100(0.1672, 0.17) == "16.7 in 100"


def test_simultaneous_submissions_get_their_own_number(saved):
    with ThreadPoolExecutor(20) as pool:
        ids = list(pool.map(lambda _: saved(), range(20)))
    assert len(set(ids)) == 20 and len(store.list_applications()) == 20


def test_stored_risk_is_exact(saved, model, priya):
    expected = model.assess(LoanApplication(**priya)).p_bad
    assert store.get_application(saved())["p_bad"] == expected
