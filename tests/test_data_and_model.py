import json

import pandas as pd
import pytest

from credit_engine.labels import CODES, MODEL_INPUTS, OPTIONS, PROTECTED
from credit_engine.reasons import ANSWER_REASONS, NUMBER_REASONS
from credit_engine.schema import LoanApplication, check_application
from credit_engine.scoring import ARTIFACTS
from loan_app.common import DATA_CSV, sample_applications

ROOT = ARTIFACTS.parents[1]
SCORED = pd.read_csv(ARTIFACTS / "test_scored.csv")


def application(rec):
    return LoanApplication(**{f: rec[f] for f in MODEL_INPUTS})


def test_dataset_matches_raw_codes():
    df = pd.read_csv(DATA_CSV)
    raw = pd.read_csv(ROOT / "D3/raw/german_credit_raw.csv")
    past = df[~df["is_test_record"]]
    assert len(past) == 1000 and (past["repayment_outcome"] == "bad").sum() == 300
    assert not df.isna().any().any()
    columns = dict(checking_account_status=1, credit_history=3, loan_purpose=4,
                   savings_balance=6, employment_duration=7, emi_pct_of_income=8,
                   other_debtors_guarantors=10, years_at_current_residence=11,
                   property_owned=12, other_loans_with=14, housing=15,
                   existing_credits_count=16, job_type=17, dependents_count=18, has_phone=19)
    assert set(columns) == set(CODES)
    for field, i in columns.items():
        assert (raw[f"Attribute{i}"].map(CODES[field]).values == past[field].values).all()
    assert (ROOT / "D3/d3_india_credit.csv").read_bytes() == DATA_CSV.read_bytes()


def test_scores_match_the_notebook(model):
    assert len(SCORED) == 289
    for rec in SCORED.to_dict("records"):
        a = model.assess(application(rec))
        assert a.p_bad == pytest.approx(rec["p_bad_lr"], abs=1e-6)
        assert a.decision == rec["decision_lr"]


def test_priya_matches_the_notebook(model, priya):
    saved = json.loads((ARTIFACTS / "priya_decision.json").read_text())
    a = model.assess(LoanApplication(**priya))
    assert (round(a.p_bad, 3), a.decision, list(a.reasons)) == (
        saved["p_bad"], saved["decision"], saved["reasons"])


def test_reasons_never_contradict_the_answers(model):
    by_text = {}
    for field, texts in ANSWER_REASONS.items():
        assert set(texts) <= set(OPTIONS[field])
        for answer, text in texts.items():
            by_text.setdefault(text, set()).add((field, answer))
    means = model.metadata["baseline"]["number_mean"]
    for rec in SCORED.to_dict("records"):
        a = model.assess(application(rec))
        assert a.decision == "reject" or not a.reasons
        assert len(a.reasons) <= 2
        assert a.needs_review == (a.decision == "reject" and not a.reasons)
        for text in a.reasons:
            if text in NUMBER_REASONS.values():
                field = next(f for f, t in NUMBER_REASONS.items() if t == text)
                assert rec[field] > means[field]
            else:
                assert any(rec[f] == v for f, v in by_text[text])


def test_emi_is_never_a_customer_reason():
    assert "emi_pct_of_income" not in ANSWER_REASONS


def test_no_protected_field_is_an_input():
    assert not set(MODEL_INPUTS) & {*PROTECTED, "gender", "marital_status"}


@pytest.mark.parametrize("change", [
    {"loan_amount_inr": 34_999}, {"loan_amount_inr": 2_579_001}, {"loan_amount_inr": None},
    {"loan_duration_months": 3}, {"loan_duration_months": 73}, {"housing": "castle"},
    {"loan_purpose": "education"}, {"gender": "female"}])
def test_invalid_answers_are_refused(priya, change):
    result, problems = check_application({**priya, **change})
    assert result is None and len(problems) == 1


def test_sample_data_for_overview():
    df = sample_applications()
    assert len(df) == 289
    assert (df["outcome"] == "approve").sum() == (SCORED["decision_lr"] == "approve").sum()
    assert df["not_repaid"].sum() == SCORED["true_bad"].sum()
