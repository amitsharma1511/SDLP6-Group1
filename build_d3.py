"""D3: India-adapted German Credit dataset + data dictionary.

Run from the repository root:  uv run python build_d3.py
Input:   D3/raw/german_credit_raw.csv (UCI dataset 144, unchanged)
Outputs: D3/ and Model_Training/Data/ (same content in both)
Same SEED + same version of this script + same Faker version => identical files.

D3-v0.2 corrects the meaning of the category codes. See credit_engine/labels.py.
"""
import numpy as np
import pandas as pd
from pathlib import Path
from faker import Faker

from credit_engine.labels import (CODES, FOREIGN_WORKER, INR_PER_DM, PERSONAL_STATUS, inr)

VERSION = "D3-v0.2"
SEED = 20260101
ROOT = Path(__file__).resolve().parent
RAW = ROOT / "D3/raw/german_credit_raw.csv"
TRAIN_NAME = "india_credit_data_derived_from_uci_statlog_german_credit_data.csv"
DATA_FILES = [ROOT / "D3/d3_india_credit.csv", ROOT / "Model_Training/Data" / TRAIN_NAME]
DICTIONARY_FILES = [ROOT / "D3/d3_data_dictionary.csv",
                    ROOT / "Model_Training/Data/d3_data_dictionary.csv"]
LIMITATION_FILES = [ROOT / "D3/d3_limitations.md",
                    ROOT / "Model_Training/Data/dataset_limitations.md"]


def age_band(a):
    return "under 25" if a < 25 else ("25 to 40" if a <= 40 else "over 40")


# ---- Priya: named test record, coded in UCI format -----------------------
# Her story: 26, salaried, lives with family, wants Rs 1.5 lakh over 24 months for
# electronics, no past loans, EMI a large share of income. These facts were fixed
# before scoring and must not be changed to obtain a particular decision.
PRIYA = dict(A1="A13", A2=24, A3="A32", A4="A44", A5=1071, A6="A63", A7="A73",
             A8=1, A9="A92", A10="A101", A11=1, A12="A122", A13=26, A14="A143",
             A15="A151", A16=1, A17="A173", A18=1, A19="A191", A20="A201",
             cls=2)  # cls is a placeholder: she has no real outcome


def main():
    rng = np.random.default_rng(SEED)
    Faker.seed(SEED)
    fake = Faker("en_IN")

    # 1. Load the raw file and standardise names to A1..A20 + cls by position
    df = pd.read_csv(RAW)
    df.columns = [f"A{i}" for i in range(1, 21)] + ["cls"]

    # 2. Append Priya
    df["is_test_record"] = False
    df = pd.concat([df, pd.DataFrame([{**PRIYA, "is_test_record": True}])],
                   ignore_index=True)

    # 3. Relabel + convert
    def relabel(code_col, field):
        return df[code_col].map(CODES[field])

    o = pd.DataFrame()
    o["checking_account_status"] = relabel("A1", "checking_account_status")
    o["loan_duration_months"] = df.A2
    o["credit_history"] = relabel("A3", "credit_history")
    o["loan_purpose"] = relabel("A4", "loan_purpose")
    o["loan_amount_inr"] = df.A5.apply(inr)
    o["savings_balance"] = relabel("A6", "savings_balance")
    o["employment_duration"] = relabel("A7", "employment_duration")
    o["emi_pct_of_income"] = relabel("A8", "emi_pct_of_income")
    o["other_debtors_guarantors"] = relabel("A10", "other_debtors_guarantors")
    o["years_at_current_residence"] = relabel("A11", "years_at_current_residence")
    o["property_owned"] = relabel("A12", "property_owned")
    o["age"] = df.A13
    o["other_loans_with"] = relabel("A14", "other_loans_with")
    o["housing"] = relabel("A15", "housing")
    o["existing_credits_count"] = relabel("A16", "existing_credits_count")
    o["job_type"] = relabel("A17", "job_type")
    o["dependents_count"] = relabel("A18", "dependents_count")
    o["has_phone"] = relabel("A19", "has_phone")
    # fairness fields
    o["personal_status"] = df.A9.map(PERSONAL_STATUS)
    o["age_band"] = df.A13.apply(age_band)
    o["foreign_worker"] = df.A20.map(FOREIGN_WORKER)
    o["repayment_outcome"] = df.cls.map({1: "good", 2: "bad"})
    assert not o.isna().any().any(), "a code has no label"

    # 4. Synthetic fields (seeded)
    n = len(o)
    o.insert(0, "applicant_id", [f"APP{100000 + i}" for i in range(n)])
    names, phones = [], []
    for _ in range(n):
        names.append(fake.name())
        phones.append(fake.phone_number())
    o.insert(1, "full_name", names)
    o.insert(2, "phone_number", phones)
    o["consent_credit_assessment"] = rng.random(n) < 0.97
    o["consent_marketing"] = rng.random(n) < 0.40
    o["lsp_source"] = rng.choice(["LSP_A", "LSP_B", "LSP_C", "LSP_D"], n, p=[.4, .3, .2, .1])
    start = pd.Timestamp("2026-01-01")
    o["application_timestamp"] = (start + pd.to_timedelta(
        rng.integers(0, 90 * 24 * 3600, n), unit="s")).strftime("%Y-%m-%d %H:%M:%S")
    o["region_tag"] = rng.choice(["metro", "urban", "rural"], n, p=[.35, .40, .25])
    o["is_test_record"] = df.is_test_record.values

    # Priya: fixed identity, consented, fixed values
    i = n - 1
    o.loc[i, ["applicant_id", "full_name", "phone_number", "lsp_source",
              "application_timestamp", "region_tag"]] = [
        "APP-PRIYA", "Priya Sharma", "+91 98765 00000", "LSP_A",
        "2026-01-15 10:30:00", "urban"]
    o.loc[i, ["consent_credit_assessment", "consent_marketing"]] = [True, False]

    o["dataset_version"] = VERSION
    for path in DATA_FILES:
        o.to_csv(path, index=False, lineterminator="\n")

    write_dictionary()
    write_limitations()
    print(f"{VERSION}: {len(o)} rows ({n-1} UCI + Priya)")


def write_dictionary():
    U, S = "UCI", "synthetic"
    # field, description, type, allowed values, source, real_or_synthetic, personal_data
    rows = [
        ("applicant_id", "Unique applicant reference", "string", "APP100000+; APP-PRIYA", S, "synthetic", "yes (identifier)"),
        ("full_name", "Fake name, random and unrelated to any other field", "string", "Faker en_IN", S, "synthetic", "yes"),
        ("phone_number", "Fake phone number", "string", "Faker en_IN", S, "synthetic", "yes"),
        ("checking_account_status", "Current account balance band (rupees)", "category", "4 bands incl. no account", U + " A1", "real (converted)", "no"),
        ("loan_duration_months", "Loan term in months", "int", "4-72", U + " A2", "real", "no"),
        ("credit_history", "Past repayment behaviour", "category", "5 values", U + " A3", "real", "no"),
        ("loan_purpose", "Reason for loan", "category", "10 values (education never occurs)", U + " A4", "real", "no"),
        ("loan_amount_inr", "Loan amount in rupees (see conversion rule)", "int", ">0, nearest Rs 1,000", U + " A5", "real (converted)", "no"),
        ("savings_balance", "Savings balance band (rupees)", "category", "5 values incl. unknown", U + " A6", "real (converted)", "no"),
        ("employment_duration", "Time in current employment", "category", "5 values", U + " A7", "real", "no"),
        ("emi_pct_of_income", "Instalment as share of income", "category", "under 20% / 20-25% / 25-35% / 35% or more", U + " A8", "real", "no"),
        ("other_debtors_guarantors", "Co-applicant or guarantor", "category", "none/co-applicant/guarantor", U + " A10", "real", "no"),
        ("years_at_current_residence", "Time at current residence", "category", "4 bands", U + " A11", "real", "no"),
        ("property_owned", "Main asset held", "category", "4 values", U + " A12", "real", "no"),
        ("age", "Age in years", "int", "19-75", U + " A13", "real", "yes"),
        ("other_loans_with", "Other instalment loans with", "category", "bank/NBFC-store/none", U + " A14", "real", "no"),
        ("housing", "Housing situation", "category", "rented/owned/free", U + " A15", "real", "no"),
        ("existing_credits_count", "Loans at this lender, including this one", "category", "1 / 2-3 / 4-5 / 6+", U + " A16", "real", "no"),
        ("job_type", "Job skill level", "category", "4 values", U + " A17", "real", "no"),
        ("dependents_count", "People financially dependent on the applicant", "category", "0 to 2 / 3 or more", U + " A18", "real", "no"),
        ("has_phone", "Has a registered phone", "category", "yes/no", U + " A19", "real", "no"),
        ("personal_status", "Sex and marital status combined. Gender cannot be recovered: one code covers non-single women and single men", "category", "4 values", U + " A9", "real", "yes (sensitive)"),
        ("age_band", "Derived from age", "category", "under 25 / 25 to 40 / over 40", U + " A13", "real (derived)", "yes"),
        ("foreign_worker", "Derived: A202 = True", "bool", "True/False", U + " A20", "real (derived)", "yes (sensitive)"),
        ("repayment_outcome", "Historical outcome label (UCI class 1/2)", "category", "good/bad", U + " class", "real", "no"),
        ("consent_credit_assessment", "Consent to credit assessment (97% True)", "bool", "True/False", S, "synthetic", "yes (consent record)"),
        ("consent_marketing", "Consent to marketing (40% True)", "bool", "True/False", S, "synthetic", "yes (consent record)"),
        ("lsp_source", "Lending service provider that sourced applicant", "category", "LSP_A-LSP_D", S, "synthetic", "no"),
        ("application_timestamp", "Application time, Jan-Mar 2026", "datetime", "YYYY-MM-DD HH:MM:SS", S, "synthetic", "no"),
        ("region_tag", "Region type (35/40/25 split)", "category", "metro/urban/rural", S, "synthetic", "no"),
        ("is_test_record", "True only for Priya", "bool", "True/False", S, "synthetic", "no"),
        ("dataset_version", "Build version", "string", VERSION, S, "synthetic", "no"),
    ]
    cols = ["field", "description", "type", "allowed_values", "source",
            "real_or_synthetic", "personal_data"]
    d = pd.DataFrame(rows, columns=cols)
    d.loc[len(d)] = ["(rule) currency conversion",
                     f"Rs = DM x {INR_PER_DM} (nominal Rs 20/DM in 1994 x 7 CPI scaling), rounded to Rs 1,000",
                     "", "", "assumption", "", ""]
    for path in DICTIONARY_FILES:
        d.to_csv(path, index=False, lineterminator="\n")


def write_limitations():
    text = (
        "# D3 limitations\n"
        "- Source is 1,000 loans from southern Germany in the 1970s; behaviour and base rates differ from India today.\n"
        "- The sample was enriched with bad loans: 30% bad is far above a normal loan book.\n"
        "- Small sample: subgroup results (e.g. under 25, foreign workers) are noisy.\n"
        f"- Rupee amounts use an assumed rule (DM x {INR_PER_DM}), not a market fact.\n"
        "- **Code meanings were corrected in D3-v0.2.** The table published with the Statlog data is wrong for many fields; we use the corrected one (Groemping 2019, UCI dataset 573). Do not use labels from D3-v0.1.\n"
        "- A few rows (about 35 of 1,000) differ from the corrected UCI file in other_loans_with, foreign_worker or housing. The original values are kept.\n"
        "- Gender cannot be recovered: one code covers both non-single women and single men. No gender fairness result can be drawn from this data.\n"
        "- Higher EMI share goes with lower risk in this sample, against business sense. Do not use it as a reason given to a customer.\n"
        "- Names, phones, consents, LSP, timestamps and regions are synthetic and unrelated to outcomes.\n"
        "- Priya is a constructed test record, not a real applicant; her repayment outcome is a placeholder.\n")
    for path in LIMITATION_FILES:
        path.write_text(text)


if __name__ == "__main__":
    main()
