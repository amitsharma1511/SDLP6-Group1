"""Reasons given to a customer for a declined application.

Wording belongs to an ANSWER, not to a field, so a reason can never contradict what the
applicant told us. An answer with no wording here is never given as a reason.

Left out on purpose:
- emi_pct_of_income, property_owned: in this data a higher EMI share and owning no
  property go with LOWER risk, against business sense.
- housing, job_type, dependents_count, has_phone: personal circumstances that are not
  actionable or not fair grounds to quote.
They can still influence the assessment, so the officer is shown them separately.
"""

ANSWER_REASONS = {
    "credit_history": {
        "past delay in repayment": "Your repayment record shows past delays.",
        "critical account / other loans elsewhere":
            "Your credit record shows a critical account or loans with other lenders."},
    "checking_account_status": {
        "no current account": "You do not have a current account with us.",
        "overdrawn (below Rs 0)": "Your current account is overdrawn.",
        "Rs 0 to under Rs 28,000": "Your current account balance is low."},
    "savings_balance": {
        "unknown / no savings account": "We could not confirm any savings.",
        "under Rs 14,000": "Your savings are low."},
    "employment_duration": {
        "unemployed": "You are not currently in employment.",
        "under 1 year": "You have been in your current job for less than a year.",
        "1 to under 4 years": "You have been in your current job for less than four years."},
    "other_loans_with": {
        "bank": "You are already repaying a loan with another bank.",
        "NBFC/store": "You are already repaying an NBFC or store loan."},
    "other_debtors_guarantors": {
        "none": "The application has no co-applicant or guarantor."},
    "existing_credits_count": {
        "4 to 5 loans": "You already have several loans with us.",
        "6 or more loans": "You already have several loans with us."},
    "years_at_current_residence": {
        "under 1 year": "You have been at your current address for less than a year."},
}
# Numbers: used only when above the average past applicant (that is what a positive
# contribution with a positive weight means; checked again in pick_reasons).
NUMBER_REASONS = {
    "loan_duration_months": "The repayment period you asked for is longer than average.",
    "loan_amount_inr": "The loan amount you asked for is higher than average.",
}
MIN_EFFECT = 0.05   # ignore answers that barely moved the assessment
MAX_REASONS = 2


def pick_reasons(answers: dict, effects: dict, averages: dict):
    """effects: how far each answer raised (+) or lowered (-) the risk against the
    average past applicant. Returns (customer reasons, fields shown to the officer only)."""
    reasons, officer_only = [], []
    for field, effect in sorted(effects.items(), key=lambda kv: -kv[1]):
        if effect < MIN_EFFECT:
            break
        if field in NUMBER_REASONS:
            text = NUMBER_REASONS[field] if answers[field] > averages[field] else None
        else:
            text = ANSWER_REASONS.get(field, {}).get(answers[field])
        if text:
            reasons.append(text)
        else:
            officer_only.append(field)
    return reasons[:MAX_REASONS], officer_only
