"""Application records and officer decisions.

Kept in a shared online Postgres database when the `database_url` secret is set (the hosted
app), otherwise in a SQLite file on this computer.

Both tables are append-only: database triggers refuse any change or delete, so the history
cannot be rewritten through the app. A changed decision is a new row.
"""
import json
import logging
import os
import sqlite3
import threading
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

import psycopg
import streamlit as st
from psycopg.rows import dict_row

DEFAULT_DB = Path(__file__).resolve().parent / "data/applications.db"
MIN_NOTE = 10

TABLES = """
CREATE TABLE IF NOT EXISTS applications (
    seq INTEGER PRIMARY KEY,
    id TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL,
    officer TEXT NOT NULL,
    applicant_name TEXT NOT NULL,
    consent INTEGER NOT NULL CHECK (consent = 1),
    partner TEXT NOT NULL,
    region TEXT NOT NULL,
    answers TEXT NOT NULL,
    p_bad DOUBLE PRECISION NOT NULL,
    approval_limit DOUBLE PRECISION NOT NULL,
    recommendation TEXT NOT NULL CHECK (recommendation IN ('approve', 'reject')),
    reasons TEXT NOT NULL,
    officer_only TEXT NOT NULL,
    needs_review INTEGER NOT NULL,
    model_version TEXT NOT NULL,
    dataset_version TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions (
    seq {auto_number},
    application_id TEXT NOT NULL REFERENCES applications(id),
    decided_at TEXT NOT NULL,
    officer TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approve', 'reject')),
    note TEXT NOT NULL,
    customer_reasons TEXT NOT NULL);
"""
SQLITE_SCHEMA = TABLES.format(auto_number="INTEGER PRIMARY KEY") + "".join(
    f"CREATE TRIGGER IF NOT EXISTS {t}_no_{op} BEFORE {op} ON {t} "
    f"BEGIN SELECT RAISE(ABORT, 'records cannot be changed'); END;\n"
    for t in ("applications", "decisions") for op in ("update", "delete"))
# The lock stops two app processes from creating the tables at the same moment.
POSTGRES_SCHEMA = (
    "SELECT pg_advisory_xact_lock(20261216);"
    + TABLES.format(auto_number="INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY")
    + """
CREATE OR REPLACE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN RAISE EXCEPTION 'records cannot be changed'; END $$;
""" + "".join(
        f"CREATE OR REPLACE TRIGGER {t}_append_only BEFORE UPDATE OR DELETE OR TRUNCATE "
        f"ON {t} FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();\n"
        for t in ("applications", "decisions")))

_ready: set[str] = set()        # databases whose tables were checked since the app started
_ready_lock = threading.Lock()


class RecordsUnavailable(Exception):
    """The online records cannot be reached."""


def _database_url():
    """The online database, or None for the local file. LOAN_APP_DB forces a local file."""
    if os.environ.get("LOAN_APP_DB"):
        return None
    try:
        return st.secrets.get("database_url") or None
    except FileNotFoundError:       # no secrets file: running locally
        return None


def is_online() -> bool:
    return _database_url() is not None


class _Postgres:
    """Gives psycopg the few calls used here, with SQLite's ? placeholders."""
    begin_numbering = "BEGIN; LOCK TABLE applications IN SHARE ROW EXCLUSIVE MODE"

    def __init__(self, connection):
        self._connection = connection

    def execute(self, sql, args=None):
        return self._connection.execute(sql.replace("?", "%s") if args else sql, args)


class _Sqlite:
    begin_numbering = "BEGIN IMMEDIATE"

    def __init__(self, connection):
        self._connection = connection

    def execute(self, sql, args=()):
        return self._connection.execute(sql, args)


@contextmanager
def _connect():
    url = _database_url()
    if url is None:
        path = Path(os.environ.get("LOAN_APP_DB", DEFAULT_DB))
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path, isolation_level=None)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript(SQLITE_SCHEMA)
            yield _Sqlite(connection)
        return
    try:
        # One short connection per action: the hosted database sleeps when idle and drops
        # open connections. prepare_threshold=None keeps pooled connection strings working.
        with closing(psycopg.connect(url, autocommit=True, row_factory=dict_row,
                                     connect_timeout=20, prepare_threshold=None)) as connection:
            with _ready_lock:
                if url not in _ready:
                    connection.execute(POSTGRES_SCHEMA)
                    _ready.add(url)
            yield _Postgres(connection)
    except (psycopg.OperationalError, psycopg.ProgrammingError) as problem:
        logging.getLogger(__name__).error("Online records: %s", type(problem).__name__)
        raise RecordsUnavailable from None


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _required(value, name):
    if not (value or "").strip():
        raise ValueError(f"{name} is required.")
    return value.strip()


def add_application(*, officer, applicant_name, consent, partner, region, application,
                    assessment) -> str:
    officer = _required(officer, "Officer name")
    applicant_name = _required(applicant_name, "Applicant name")
    if consent is not True:
        raise ValueError("The applicant must consent to a credit assessment first.")
    with _connect() as db:
        db.execute(db.begin_numbering)      # one at a time, so numbers stay unique
        try:
            n = db.execute("SELECT COALESCE(MAX(seq), 0) + 1 AS n "
                           "FROM applications").fetchone()["n"]
            app_id = f"LA-{n:05d}"
            db.execute(
                "INSERT INTO applications VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (n, app_id, _now(), officer, applicant_name, 1, partner, region,
                 application.model_dump_json(), assessment.p_bad, assessment.limit,
                 assessment.decision, json.dumps(assessment.reasons),
                 json.dumps(assessment.officer_only), int(assessment.needs_review),
                 assessment.model_version, assessment.dataset_version))
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
    return app_id


def _application(row):
    d = dict(row)
    for k in ("answers", "reasons", "officer_only"):
        d[k] = json.loads(d[k])
    d["needs_review"] = bool(d["needs_review"])
    return d


def get_application(app_id):
    """One application with its full decision history (oldest first), or None."""
    with _connect() as db:
        row = db.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        if row is None:
            return None
        history = [dict(r) for r in db.execute(
            "SELECT * FROM decisions WHERE application_id = ? ORDER BY seq", (app_id,))]
    for h in history:
        h["customer_reasons"] = json.loads(h["customer_reasons"])
    return {**_application(row), "history": history}


def list_applications():
    """All applications, newest first, each with its latest decision (None = pending)."""
    with _connect() as db:
        latest = {r["application_id"]: dict(r) for r in
                  db.execute("SELECT * FROM decisions ORDER BY seq")}
        rows = [_application(r) for r in
                db.execute("SELECT * FROM applications ORDER BY seq DESC")]
    return [{**r, "final": latest.get(r["id"])} for r in rows]


def add_decision(app_id, *, officer, decision, note="", customer_reason=""):
    """Record the officer's decision. A written explanation is required when it differs
    from the recommendation or changes an earlier decision. A decline always carries at
    least one reason for the customer."""
    officer = _required(officer, "Officer name")
    app = get_application(app_id)
    if app is None:
        raise ValueError("Application not found.")
    note, customer_reason = note.strip(), customer_reason.strip()
    if (decision != app["recommendation"] or app["history"]) and len(note) < MIN_NOTE:
        raise ValueError("Please explain your decision in a sentence.")
    reasons = []
    if decision == "reject":
        reasons = list(app["reasons"]) or [customer_reason]
        if len(reasons[0]) < MIN_NOTE:
            raise ValueError("Please write the reason the customer should be given.")
    with _connect() as db:
        db.execute("INSERT INTO decisions (application_id, decided_at, officer, decision, "
                   "note, customer_reasons) VALUES (?,?,?,?,?,?)",
                   (app_id, _now(), officer, decision, note, json.dumps(reasons)))
