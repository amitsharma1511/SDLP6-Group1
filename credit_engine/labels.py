"""Meaning of every code in the German Credit data, and the fields the model uses.

The code table published with the Statlog version of this dataset is wrong for many
fields. The meanings below follow the corrected table: Groemping (2019), "South German
Credit (UPDATE)", UCI dataset 573, codetable.txt. The codes themselves (A11, A12, ...)
are unchanged; only their meaning differs.
"""

# Currency rule (ASSUMPTION, not a market fact): nominal Rs 20 per DM in 1994,
# scaled by about 7x for Indian inflation since, rounded to the nearest Rs 1,000.
INR_PER_DM = 20 * 7


def inr(dm):
    return int(round(dm * INR_PER_DM, -3))


CODES = {
    "checking_account_status": {
        "A11": "no current account",
        "A12": "overdrawn (below Rs 0)",
        "A13": "Rs 0 to under Rs 28,000",
        "A14": "Rs 28,000 or more, or salary account for 1+ year"},
    "credit_history": {
        "A30": "past delay in repayment",
        "A31": "critical account / other loans elsewhere",
        "A32": "no loans taken / all loans repaid on time",
        "A33": "existing loans repaid on time so far",
        "A34": "all loans at this lender repaid on time"},
    "loan_purpose": {
        "A40": "other", "A41": "new vehicle", "A42": "used vehicle",
        "A43": "furniture/equipment", "A44": "TV/electronics", "A45": "home appliances",
        "A46": "repairs", "A47": "education", "A48": "vacation", "A49": "retraining",
        "A410": "business"},
    "savings_balance": {
        "A61": "unknown / no savings account",
        "A62": "under Rs 14,000",
        "A63": "Rs 14,000 to under Rs 70,000",
        "A64": "Rs 70,000 to under Rs 1.40 lakh",
        "A65": "Rs 1.40 lakh or more"},
    "employment_duration": {
        "A71": "unemployed", "A72": "under 1 year", "A73": "1 to under 4 years",
        "A74": "4 to under 7 years", "A75": "7 years or more"},
    "emi_pct_of_income": {
        1: "35% or more", 2: "25% to under 35%", 3: "20% to under 25%", 4: "under 20%"},
    "other_debtors_guarantors": {
        "A101": "none", "A102": "co-applicant", "A103": "guarantor"},
    "years_at_current_residence": {
        1: "under 1 year", 2: "1 to under 4 years", 3: "4 to under 7 years",
        4: "7 years or more"},
    "property_owned": {
        "A121": "no property / unknown", "A122": "owns car or other asset",
        "A123": "life insurance / savings plan", "A124": "owns land/house"},
    "other_loans_with": {"A141": "bank", "A142": "NBFC/store", "A143": "none"},
    "housing": {"A151": "free (family/employer)", "A152": "rented", "A153": "owned"},
    "existing_credits_count": {
        1: "1 loan", 2: "2 to 3 loans", 3: "4 to 5 loans", 4: "6 or more loans"},
    "job_type": {
        "A171": "unemployed/unskilled non-resident", "A172": "unskilled resident",
        "A173": "skilled employee", "A174": "management/self-employed/highly skilled"},
    "dependents_count": {1: "0 to 2", 2: "3 or more"},
    "has_phone": {"A191": "no", "A192": "yes"},
}

# Protected fields: fairness tests only, never model inputs.
# One code covers both non-single women and single men, so gender cannot be recovered.
PERSONAL_STATUS = {
    "A91": "male, divorced/separated",
    "A92": "female non-single, or male single",
    "A93": "male, married/widowed",
    "A94": "female, single"}
FOREIGN_WORKER = {"A201": False, "A202": True}

PROTECTED = ["personal_status", "age", "age_band", "foreign_worker"]

NUMERIC = ["loan_duration_months", "loan_amount_inr"]
# Bands stored in the source data as 1, 2, 3, 4: the model reads them in this order.
ORDINAL = ["emi_pct_of_income", "years_at_current_residence", "existing_credits_count",
           "dependents_count"]
CATEGORICAL = ["checking_account_status", "credit_history", "loan_purpose",
               "savings_balance", "employment_duration", "other_debtors_guarantors",
               "property_owned", "other_loans_with", "housing", "job_type", "has_phone"]
MODEL_INPUTS = ["checking_account_status", "loan_duration_months", "credit_history",
                "loan_purpose", "loan_amount_inr", "savings_balance", "employment_duration",
                "emi_pct_of_income", "other_debtors_guarantors",
                "years_at_current_residence", "property_owned", "other_loans_with",
                "housing", "existing_credits_count", "job_type", "dependents_count",
                "has_phone"]

# Answers offered on the form. Education is in the code table but no past applicant
# has it, so the model knows nothing about it and it is not offered.
UNSEEN = {"loan_purpose": {"education"}}
OPTIONS = {field: [v for v in codes.values() if v not in UNSEEN.get(field, set())]
           for field, codes in CODES.items()}

# Range covered by the past applicants.
AMOUNT_MIN, AMOUNT_MAX = 35_000, 2_579_000
TERM_MIN, TERM_MAX = 4, 72
