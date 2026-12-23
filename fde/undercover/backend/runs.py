"""Runs of the agent over the queue: the cap, the to-do list and the finish."""

import json
import sqlite3

from fastapi import HTTPException

from backend.claims import claim_row
from backend.models import Run, Todo
from backend.rules import now

RUNNING = "running"


def run_row(db: sqlite3.Connection, run_id: int) -> sqlite3.Row:
    """Return a run's row, or a 404."""
    row = db.execute("SELECT * FROM runs WHERE run_id = ?", [run_id]).fetchone()
    if not row:
        raise HTTPException(404, f"There is no run {run_id}.")
    return row


def worked(db: sqlite3.Connection, run_id: int) -> int:
    """Count the claims a run has started."""
    return db.execute(
        "SELECT count(*) FROM claims WHERE run_id = ?", [run_id]
    ).fetchone()[0]


def one_run(db: sqlite3.Connection, run_id: int) -> Run:
    """Return a run with its to-do list."""
    row = dict(run_row(db, run_id))
    return Run(
        **row | {"todos": json.loads(row["todos"]), "claims_worked": worked(db, run_id)}
    )


def current(db: sqlite3.Connection) -> Run | None:
    """Return the latest run, if there is one."""
    row = db.execute("SELECT max(run_id) FROM runs").fetchone()
    return one_run(db, row[0]) if row[0] else None


def fail_claim(db: sqlite3.Connection, claim_id: str) -> None:
    """Count a failed attempt: back to waiting, or to a handler the second time."""
    failed = db.execute(
        "UPDATE claims SET attempts = attempts + 1, status = CASE"
        " WHEN attempts + 1 >= 2 THEN 'left_for_handler' ELSE 'waiting' END"
        " WHERE claim_id = ? AND status = 'in_progress'",
        [claim_id],
    ).rowcount
    if not failed:
        status = claim_row(db, claim_id)["status"].replace("_", " ")
        raise HTTPException(409, f"{claim_id} is {status}, so it can't fail.")


def end(db: sqlite3.Connection, run_id: int, status: str, summary: str | None) -> None:
    """Close a running run, or refuse."""
    closed = db.execute(
        "UPDATE runs SET status = ?, summary = ?, finished_at = ?"
        " WHERE run_id = ? AND status = ?",
        [status, summary, now(), run_id, RUNNING],
    ).rowcount
    if not closed:
        raise HTTPException(409, f"Run {run_id} has already ended.")


def fail_run(db: sqlite3.Connection, run_id: int) -> None:
    """End a run as failed and put back the claims it left in progress."""
    end(db, run_id, "failed", None)
    left = db.execute(
        "SELECT claim_id FROM claims WHERE run_id = ? AND status = 'in_progress'",
        [run_id],
    )
    for row in left.fetchall():
        fail_claim(db, row["claim_id"])


def start(db: sqlite3.Connection, cap: int) -> int:
    """Start a run, ending any earlier run that was interrupted."""
    for row in db.execute("SELECT run_id FROM runs WHERE status = ?", [RUNNING]):
        fail_run(db, row["run_id"])
    return db.execute(
        "INSERT INTO runs (cap, started_at) VALUES (?, ?) RETURNING run_id",
        [cap, now()],
    ).fetchone()["run_id"]


def running(db: sqlite3.Connection, run_id: int) -> sqlite3.Row:
    """Return a run that is still running, or refuse."""
    row = run_row(db, run_id)
    if row["status"] != RUNNING:
        raise HTTPException(409, f"Run {run_id} has already ended.")
    return row


def start_claim(db: sqlite3.Connection, claim_id: str, run_id: int) -> None:
    """Start a waiting claim in a run that has room under its cap."""
    run = running(db, run_id)
    claim = claim_row(db, claim_id)
    if claim["run_id"] != run_id and worked(db, run_id) >= run["cap"]:
        raise HTTPException(
            409, f"Run {run_id} has reached its cap of {run['cap']} claims."
        )
    moved = db.execute(
        "UPDATE claims SET status = 'in_progress', run_id = ?"
        " WHERE claim_id = ? AND status = 'waiting'",
        [run_id, claim_id],
    ).rowcount
    if not moved:
        status = claim["status"].replace("_", " ")
        raise HTTPException(409, f"{claim_id} is {status}, so it can't start.")


def save_todos(db: sqlite3.Connection, run_id: int, todos: list[Todo]) -> None:
    """Replace a running run's to-do list."""
    running(db, run_id)
    db.execute(
        "UPDATE runs SET todos = ? WHERE run_id = ?",
        [json.dumps([todo.model_dump() for todo in todos]), run_id],
    )


def finish(db: sqlite3.Connection, run_id: int, summary: str) -> None:
    """Finish a run, unless a claim is still in progress or was missed."""
    run = running(db, run_id)
    busy = db.execute(
        "SELECT claim_id FROM claims WHERE run_id = ? AND status = 'in_progress'",
        [run_id],
    ).fetchall()
    if busy:
        names = ", ".join(row["claim_id"] for row in busy)
        raise HTTPException(409, f"These claims are still in progress: {names}.")
    missed = waiting_within_cap(db, run_id, run["cap"] - worked(db, run_id))
    if missed:
        raise HTTPException(
            409, f"These waiting claims still fit in this run: {', '.join(missed)}."
        )
    end(db, run_id, "finished", summary)


def waiting_within_cap(db: sqlite3.Connection, run_id: int, room: int) -> list[str]:
    """List waiting claims this run started and must retry, then new ones with room."""
    retries = [
        row["claim_id"]
        for row in db.execute(
            "SELECT claim_id FROM claims WHERE run_id = ? AND status = 'waiting'"
            " ORDER BY position",
            [run_id],
        )
    ]
    new = [
        row["claim_id"]
        for row in db.execute(
            "SELECT claim_id FROM claims WHERE status = 'waiting'"
            " AND run_id IS NOT ? ORDER BY position LIMIT ?",
            [run_id, max(room, 0)],
        )
    ]
    return retries + new
