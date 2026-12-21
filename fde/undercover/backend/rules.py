"""The moves a claim can make, and the rules on paying it."""

import json
import sqlite3
from datetime import UTC, datetime

from fastapi import HTTPException

from backend.claims import claim_row
from backend.models import DecisionInput
from backend.seed import load


def now() -> str:
    """Return the current time."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def move(db: sqlite3.Connection, claim_id: str, old: str, new: str) -> None:
    """Move a claim from one state to another, or refuse."""
    moved = db.execute(
        "UPDATE claims SET status = ? WHERE claim_id = ? AND status = ?",
        [new, claim_id, old],
    ).rowcount
    if not moved:
        status = claim_row(db, claim_id)["status"].replace("_", " ")
        raise HTTPException(
            409, f"{claim_id} is {status}, so it can't become {new.replace('_', ' ')}."
        )


def decide(db: sqlite3.Connection, claim_id: str, decision: DecisionInput) -> None:
    """Record a decision, and hold a large payout for sign-off."""
    over_limit = decision.payout > load("company")["payout_approval_limit"]
    move(
        db,
        claim_id,
        "in_progress",
        "waiting_for_sign_off" if over_limit else "decided",
    )
    db.execute(
        "INSERT INTO decisions"
        " (claim_id, decision, payout, reasons, policy_section, decided_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [
            claim_id,
            decision.decision,
            decision.payout,
            decision.reasons,
            decision.policy_section,
            now(),
        ],
    )


def pay(db: sqlite3.Connection, claim_id: str, amount: float) -> None:
    """Pay an approved claim once, after any sign-off it needs."""
    status = claim_row(db, claim_id)["status"]
    if status == "waiting_for_sign_off":
        raise HTTPException(
            409, "This payout needs a handler's sign-off before it can be paid."
        )
    paid = db.execute(
        "UPDATE decisions SET paid_amount = payout, paid_at = ?"
        " WHERE claim_id = ? AND decision = 'approve' AND payout = ?"
        " AND paid_at IS NULL",
        [now(), claim_id, amount],
    ).rowcount
    if not paid:
        raise HTTPException(
            409,
            "Only an approved claim can be paid, once, for the exact payout approved.",
        )


def may_sign_off(handler: dict) -> bool:
    """Check that a handler may approve payouts over the limit."""
    return handler["can_approve_over_limit"]


def sign_off(db: sqlite3.Connection, claim_id: str, handler_id: str) -> None:
    """Sign off a large payout and pay it."""
    row = db.execute(
        "SELECT record FROM handlers WHERE handler_id = ?", [handler_id]
    ).fetchone()
    if not row:
        raise HTTPException(404, f"There is no handler {handler_id}.")
    handler = json.loads(row["record"])
    if not may_sign_off(handler):
        raise HTTPException(409, f"{handler['name']} can't sign off this payout.")
    move(db, claim_id, "waiting_for_sign_off", "decided")
    payout = db.execute(
        "UPDATE decisions SET signed_off_by = ?, signed_off_at = ?"
        " WHERE claim_id = ? RETURNING payout",
        [handler["name"], now(), claim_id],
    ).fetchone()["payout"]
    pay(db, claim_id, payout)
