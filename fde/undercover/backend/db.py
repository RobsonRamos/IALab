"""The SQLite database."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Annotated

from fastapi import Depends

DEFAULT_PATH = Path(__file__).parent / "undercover.db"

SCHEMA = """
DROP TABLE IF EXISTS steps;
DROP TABLE IF EXISTS decisions;
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS runs;
DROP TABLE IF EXISTS policies;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS handlers;

CREATE TABLE policies (policy_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE customers (customer_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE handlers (handler_id TEXT PRIMARY KEY, record TEXT NOT NULL);
CREATE TABLE runs (
    run_id INTEGER PRIMARY KEY,
    cap INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',
    todos TEXT NOT NULL DEFAULT '[]',
    summary TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE claims (
    position INTEGER PRIMARY KEY,
    claim_id TEXT NOT NULL UNIQUE,
    policy_id TEXT NOT NULL REFERENCES policies,
    customer_id TEXT NOT NULL REFERENCES customers,
    status TEXT NOT NULL DEFAULT 'waiting',
    attempts INTEGER NOT NULL DEFAULT 0,
    run_id INTEGER REFERENCES runs,
    record TEXT NOT NULL
);
CREATE TABLE decisions (
    claim_id TEXT PRIMARY KEY REFERENCES claims (claim_id),
    decision TEXT NOT NULL,
    payout REAL NOT NULL,
    reasons TEXT NOT NULL,
    policy_section TEXT NOT NULL,
    decided_at TEXT NOT NULL,
    signed_off_by TEXT,
    signed_off_at TEXT,
    paid_amount REAL,
    paid_at TEXT
);
CREATE TABLE steps (
    step_id INTEGER PRIMARY KEY,
    claim_id TEXT NOT NULL REFERENCES claims (claim_id),
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    """Open the database at UNDERCOVER_DB, or the default path."""
    connection = sqlite3.connect(
        os.getenv("UNDERCOVER_DB") or DEFAULT_PATH, check_same_thread=False
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def session() -> Iterator[sqlite3.Connection]:
    """Give a request its own connection, and commit if the request succeeds."""
    with closing(connect()) as connection, connection:
        yield connection


# The function scope commits before the response is sent.
Database = Annotated[sqlite3.Connection, Depends(session, scope="function")]
