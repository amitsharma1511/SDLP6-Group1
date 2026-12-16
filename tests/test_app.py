import re

import pytest
from streamlit.testing.v1 import AppTest

from credit_engine.labels import OPTIONS
from credit_engine.reasons import ANSWER_REASONS, NUMBER_REASONS
from credit_engine.schema import FIELD_NAMES
from loan_app import store
from loan_app.letter import decision_letter

BANNED = re.compile(r"\b(auc|coefficients?|probabilit\w+|thresholds?|champion|challenger|"
                    r"features?|logistic|regression|gradient|p_bad|model|classifier|"
                    r"false (positive|negative)s?)\b", re.I)


def start():
    at = AppTest.from_file("../loan_app/app.py", default_timeout=60).run()
    at.sidebar.text_input(key="officer").set_value("Asha").run()
    return at


def open_page(at, name):
    at.switch_page(f"screens/{name}.py").run()
    assert not at.exception
    return at


def click(at, label):
    next(b for b in at.button if b.label == label).click().run()
    assert not at.exception
    return at


def words(at):
    out = []
    for group in (at.title, at.subheader, at.markdown, at.caption, at.text, at.info,
                  at.success, at.warning, at.error):
        out += [x.value for x in group]
    for group in (at.metric, at.button, at.selectbox, at.text_input, at.text_area,
                  at.number_input, at.checkbox, at.radio, at.slider, at.tabs, at.expander):
        for x in group:
            out += [x.label, str(getattr(x, "help", "") or "")]
    out += [str(m.value) for m in at.metric]
    return out


def check_language(at):
    for text in words(at):
        assert not BANNED.search(text), text


def submit_priya(at):
    open_page(at, "new_application")
    click(at, "Load demo applicant")
    at.checkbox(key="f_consent").check()
    return click(at, "Get recommendation")


def test_empty_form_lists_every_problem():
    at = AppTest.from_file("../loan_app/app.py", default_timeout=60).run()
    check_language(at)
    click(at, "Get recommendation")
    assert at.error[0].value.count("\n- ") == 22      # 17 answers + 4 details + consent
    assert store.list_applications() == []


def test_consent_is_enforced_on_the_form():
    at = click(start(), "Load demo applicant")
    click(at, "Get recommendation")
    assert at.error[0].value.count("\n- ") == 1 and "Consent" in at.error[0].value
    assert store.list_applications() == []


def test_full_journey():
    at = submit_priya(start())
    assert at.title[0].value == "Decision"
    assert "Decline" in at.error[0].value
    check_language(at)

    at.radio[0].set_value("approve").run()
    click(at, "Record decision")
    assert "explain" in at.error[-1].value
    at.text_area[0].set_value("Salary slips show a stable income.")
    click(at, "Record decision")
    assert any("Final decision: Approved" in m.value for m in at.markdown)
    check_language(at)

    open_page(at, "applications")
    at.text_input(key="search").set_value("priya").run()
    assert at.dataframe[0].value["Status"].tolist() == ["Approved"]
    at.selectbox(key="open_case").set_value("LA-00001").run()
    assert not at.exception
    check_language(at)
    assert not BANNED.search(decision_letter(store.get_application("LA-00001")))

    open_page(at, "overview")
    values = {m.label: m.value for m in at.tabs[0].metric}
    assert values["Applications"] == "1"
    assert values["Amount approved"] == "Rs 1.50 lakh"
    assert values["Override rate"] == "100%"
    check_language(at)


@pytest.mark.parametrize("page", ["decision", "applications", "overview"])
def test_pages_work_with_no_applications(page):
    check_language(open_page(start(), page))


def test_what_if_moves_but_never_saves():
    at = open_page(start(), "overview")
    before = {m.label: m.value for m in at.tabs[2].metric}
    at.slider(key="limit").set_value(40).run()
    after = {m.label: m.value for m in at.tabs[2].metric}
    assert int(after["Approved"]) > int(before["Approved"])
    assert int(after["Approved but did not repay"]) > int(before["Approved but did not repay"])
    submit_priya(at)
    assert store.list_applications()[0]["approval_limit"] == 0.17


def test_fixed_wording_is_plain():
    texts = [*FIELD_NAMES.values(), *NUMBER_REASONS.values()]
    for d in (*ANSWER_REASONS.values(),):
        texts += d.values()
    for options in OPTIONS.values():
        texts += options
    for text in texts:
        assert not BANNED.search(text), text


def test_unreachable_records_give_a_plain_message(monkeypatch):
    monkeypatch.setattr(store, "_database_url",
                        lambda: "postgresql://u:hunter2@127.0.0.1:1/none?connect_timeout=2")
    at = AppTest.from_file("../loan_app/app.py", default_timeout=60).run()
    assert any("Shared online records" in c.value for c in at.sidebar.caption)
    at.switch_page("screens/applications.py").run()
    assert not at.exception
    assert "cannot reach" in at.error[0].value and "hunter2" not in at.error[0].value


def test_local_records_are_labelled():
    assert any("Records on this computer" in c.value for c in start().sidebar.caption)
