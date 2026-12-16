"""Formatting, shared wording and shared data loading for all screens."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from credit_engine.labels import MODEL_INPUTS
from credit_engine.schema import LoanApplication
from credit_engine.scoring import ARTIFACTS, CreditModel

DATA_CSV = (ARTIFACTS.parent / "Data"
            / "india_credit_data_derived_from_uci_statlog_german_credit_data.csv")
PARTNERS = {"LSP_A": "Partner A", "LSP_B": "Partner B", "LSP_C": "Partner C",
            "LSP_D": "Partner D"}
REGIONS = {"metro": "Metro", "urban": "Urban", "rural": "Rural"}
OUTCOME = {"approve": "Approve", "reject": "Decline"}
OUTCOME_DONE = {"approve": "Approved", "reject": "Declined"}
NOTICE = ("Demonstration only. Assessments are based on historical German loans and must "
          "not be used for real lending decisions.")


@st.cache_resource
def get_model():
    return CreditModel.load()


@st.cache_data
def source_records():
    return pd.read_csv(DATA_CSV).set_index("applicant_id")


@st.cache_data(show_spinner="Preparing sample data...")
def sample_applications():
    """The 289 past applicants the model was not built on, with their known outcome."""
    scored = pd.read_csv(ARTIFACTS / "test_scored.csv")
    source = source_records().loc[scored["applicant_id"]]
    records = scored.to_dict("records")
    assessed = get_model().assess_many(
        [LoanApplication(**{f: rec[f] for f in MODEL_INPUTS}) for rec in records])
    rows = []
    for rec, a, (_, src) in zip(records, assessed, source.iterrows()):
        rows.append({"amount": rec["loan_amount_inr"], "purpose": rec["loan_purpose"],
                     "partner": PARTNERS[src["lsp_source"]],
                     "region": REGIONS[src["region_tag"]],
                     "outcome": a.decision, "overridden": False, "reasons": list(a.reasons),
                     "p_bad": a.p_bad, "not_repaid": bool(rec["true_bad"])})
    return pd.DataFrame(rows)


def rupees(n) -> str:
    """Indian digit grouping: 1250000 -> Rs 12,50,000."""
    s = str(int(round(n)))
    head, tail = s[:-3], s[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "Rs " + ",".join(groups + [tail])


def rupees_short(n) -> str:
    if n >= 1e7:
        return f"Rs {n / 1e7:.2f} crore"
    if n >= 1e5:
        return f"Rs {n / 1e5:.2f} lakh"
    return rupees(n)


def in_100(p, limit=None) -> str:
    """'23 in 100'. One decimal when rounding would hide which side of the limit it is on."""
    x = p * 100
    close = limit is not None and abs(p - limit) < 0.01
    return f"{x:.1f} in 100" if close else f"{x:.0f} in 100"


def local_time(iso) -> str:
    return (datetime.fromisoformat(iso).astimezone(ZoneInfo("Asia/Kolkata"))
            .strftime("%d %b %Y, %H:%M"))


def officer_name() -> str:
    return (st.session_state.get("officer") or "").strip()
