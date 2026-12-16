"""Customer decision letter: one self-contained, printable HTML page."""
from html import escape

from loan_app.common import local_time, rupees


def decision_letter(app: dict) -> str:
    final = app["history"][-1]
    a = app["answers"]
    e = lambda v: escape(str(v))
    loan = (f"{rupees(a['loan_amount_inr'])} over {a['loan_duration_months']} months")
    if final["decision"] == "approve":
        subject = "Your loan application has been approved"
        body = (f"<p>We are pleased to tell you that your application for {e(loan)} has been "
                "approved, subject to final documents and the loan agreement.</p>")
    else:
        items = "".join(f"<li>{e(r)}</li>" for r in final["customer_reasons"])
        body = (f"<p>Thank you for applying for {e(loan)}. We are sorry that we cannot offer "
                f"you this loan at present.</p><p>The main reasons were:</p><ul>{items}</ul>"
                "<p>If any of this is incorrect or your circumstances have changed, please "
                "tell us and we will look at your application again.</p>")
        subject = "Your loan application"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(subject)} - {e(app['id'])}</title>
<style>
body {{ font: 16px/1.6 Georgia, serif; color: #1d2733; background: #fff;
       max-width: 640px; margin: 48px auto; padding: 0 20px; }}
h1 {{ font-size: 22px; }} .meta, .foot {{ color: #56616e; font-size: 14px; }}
.foot {{ border-top: 1px solid #d5dae0; margin-top: 40px; padding-top: 12px; }}
</style></head><body>
<p class="meta">{e(local_time(final['decided_at']))}<br>Application {e(app['id'])}</p>
<h1>{e(subject)}</h1>
<p>Dear {e(app['applicant_name'])},</p>
{body}
<p>An automated assessment helped with this application. The final decision was made by a
member of our team, {e(final['officer'])}. You can ask them to explain the decision or to
review it.</p>
<p>Yours sincerely,<br>{e(final['officer'])}<br>Lending team</p>
<p class="foot">Demonstration letter. Not a real lending decision.</p>
</body></html>"""
