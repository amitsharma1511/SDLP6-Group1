"""What a loan application must contain before it can be assessed."""
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from .labels import AMOUNT_MAX, AMOUNT_MIN, MODEL_INPUTS, OPTIONS, TERM_MAX, TERM_MIN

FIELD_NAMES = {
    "loan_amount_inr": "Loan amount",
    "loan_duration_months": "Repayment period",
    "loan_purpose": "Purpose of the loan",
    "checking_account_status": "Current account",
    "savings_balance": "Savings",
    "credit_history": "Repayment history",
    "emi_pct_of_income": "EMI as a share of income",
    "other_loans_with": "Other instalment loans",
    "existing_credits_count": "Loans with us, including this one",
    "other_debtors_guarantors": "Co-applicant or guarantor",
    "property_owned": "Main asset owned",
    "employment_duration": "Time in current job",
    "job_type": "Type of work",
    "housing": "Housing",
    "years_at_current_residence": "Time at current address",
    "dependents_count": "People who depend on the applicant financially",
    "has_phone": "Registered phone",
}


class LoanApplication(BaseModel):
    """The 17 answers the assessment uses. Age, gender, marital status and nationality
    are deliberately absent, and unknown fields are refused."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    loan_amount_inr: int
    loan_duration_months: int
    loan_purpose: str
    checking_account_status: str
    savings_balance: str
    credit_history: str
    emi_pct_of_income: str
    other_loans_with: str
    existing_credits_count: str
    other_debtors_guarantors: str
    property_owned: str
    employment_duration: str
    job_type: str
    housing: str
    years_at_current_residence: str
    dependents_count: str
    has_phone: str

    @field_validator("loan_amount_inr")
    @classmethod
    def _amount(cls, v):
        if not AMOUNT_MIN <= v <= AMOUNT_MAX:
            raise ValueError("must be between Rs 35,000 and Rs 25.79 lakh")
        return v

    @field_validator("loan_duration_months")
    @classmethod
    def _term(cls, v):
        if not TERM_MIN <= v <= TERM_MAX:
            raise ValueError(f"must be between {TERM_MIN} and {TERM_MAX} months")
        return v

    @field_validator(*OPTIONS)
    @classmethod
    def _option(cls, v, info):
        if v not in OPTIONS[info.field_name]:
            raise ValueError("please choose one of the listed options")
        return v


assert set(LoanApplication.model_fields) == set(MODEL_INPUTS)


def check_application(answers: dict[str, Any]) -> tuple[LoanApplication | None, list[str]]:
    """Return (application, []) or (None, problems in plain words)."""
    try:
        return LoanApplication(**answers), []
    except ValidationError as e:
        problems = []
        for err in e.errors():
            name = FIELD_NAMES.get(str(err["loc"][0]), str(err["loc"][0]))
            if err["type"] == "value_error":
                text = str(err["ctx"]["error"])
            elif err["type"] == "extra_forbidden":
                text = "is not part of the assessment"
            else:
                text = "is missing or not valid"
            problems.append(f"{name}: {text}")
        return None, problems
