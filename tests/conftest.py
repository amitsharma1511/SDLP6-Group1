import os

import psycopg
import pytest

from credit_engine.labels import MODEL_INPUTS
from credit_engine.schema import LoanApplication
from loan_app import store
from loan_app.common import get_model, source_records


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("LOAN_APP_DB", str(tmp_path / "test.db"))


@pytest.fixture(params=["sqlite", "postgres"])
def database(request, monkeypatch):
    """Run a test on both databases. Postgres needs a THROWAWAY server: set TEST_POSTGRES_URL.
    Its tables are dropped each time, so never point this at real records."""
    if request.param == "postgres":
        url = os.environ.get("TEST_POSTGRES_URL")
        if not url:
            pytest.skip("TEST_POSTGRES_URL is not set")
        with psycopg.connect(url, autocommit=True) as db:
            db.execute("DROP TABLE IF EXISTS decisions, applications")
        store._ready.clear()
        monkeypatch.setattr(store, "_database_url", lambda: url)


@pytest.fixture(scope="session")
def model():
    return get_model()


@pytest.fixture
def priya():
    rec = source_records().loc["APP-PRIYA"]
    return {f: rec[f] if isinstance(rec[f], str) else int(rec[f]) for f in MODEL_INPUTS}


@pytest.fixture
def saved(model, priya):
    """Save Priya's application; returns a function so tests can vary the answers."""
    def save(**changes):
        application = LoanApplication(**{**priya, **changes})
        return store.add_application(
            officer="Asha", applicant_name="Priya Sharma", consent=True, partner="LSP_A",
            region="urban", application=application, assessment=model.assess(application))
    return save
