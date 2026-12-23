"""Reading claims."""

import json
import sqlite3

from fastapi import HTTPException

from backend.models import Claim, ClaimSummary, History, Policy
from backend.seed import load

CLAIMS = """
SELECT claims.*, customers.record ->> 'name' AS customer_name
FROM claims JOIN customers USING (customer_id)
"""


def claim_row(db: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    """Return a claim's row, or a 404."""
    row = db.execute(CLAIMS + "WHERE claim_id = ?", [claim_id]).fetchone()
    if not row:
        raise HTTPException(404, f"There is no claim {claim_id}.")
    return row


def claim_fields(db: sqlite3.Connection, row: sqlite3.Row) -> dict:
    """Combine a claim's record with its state and decision."""
    decision = db.execute(
        "SELECT * FROM decisions WHERE claim_id = ?", [row["claim_id"]]
    ).fetchone()
    return json.loads(row["record"]) | {
        "customer_name": row["customer_name"],
        "status": row["status"],
        "attempts": row["attempts"],
        "decision": dict(decision) if decision else None,
    }


def all_claims(db: sqlite3.Connection) -> list[ClaimSummary]:
    """Return every claim in queue order."""
    rows = db.execute(CLAIMS + "ORDER BY position").fetchall()
    return [ClaimSummary(**claim_fields(db, row)) for row in rows]


def one_claim(db: sqlite3.Connection, claim_id: str) -> Claim:
    """Return one claim in full."""
    return Claim(**claim_fields(db, claim_row(db, claim_id)))


def policy_for(db: sqlite3.Connection, claim_id: str) -> Policy:
    """Return the claim's policy with its plan's limits and add-ons."""
    policy_id = claim_row(db, claim_id)["policy_id"]
    row = db.execute(
        "SELECT record FROM policies WHERE policy_id = ?", [policy_id]
    ).fetchone()
    policy = json.loads(row["record"])
    catalog = load("plans")
    plan = next(p for p in catalog["plans"] if p["plan"] == policy["plan"])
    add_ons = [a for a in catalog["add_ons"] if a["add_on"] in policy["add_ons"]]
    return Policy(**policy | {"plan": plan, "add_ons": add_ons})


def history_for(db: sqlite3.Connection, claim_id: str) -> History:
    """Return the customer's earlier claims, without their contact details."""
    customer_id = claim_row(db, claim_id)["customer_id"]
    row = db.execute(
        "SELECT record FROM customers WHERE customer_id = ?", [customer_id]
    ).fetchone()
    return History(**json.loads(row["record"]))
