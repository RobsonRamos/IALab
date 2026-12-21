"""The UnderCover backend."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend import claims, rules
from backend.db import Database
from backend.models import (
    Claim,
    ClaimSummary,
    DecisionInput,
    Handler,
    History,
    PaymentInput,
    Policy,
    SignOffInput,
    Text,
)
from backend.seed import DATA, seed_if_empty


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Seed the database on the first start."""
    seed_if_empty()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims(db: Database) -> list[ClaimSummary]:
    """List every claim in queue order."""
    return claims.all_claims(db)


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str, db: Database) -> Claim:
    """Get one claim in full, with its decision."""
    return claims.one_claim(db, claim_id)


@app.get("/api/claims/{claim_id}/policy", operation_id="get_policy")
def get_policy(claim_id: str, db: Database) -> Policy:
    """Get the claim's policy, with its plan's limits and add-ons."""
    return claims.policy_for(db, claim_id)


@app.get("/api/claims/{claim_id}/history", operation_id="get_claim_history")
def get_claim_history(claim_id: str, db: Database) -> History:
    """Get the earlier claims of the claim's customer."""
    return claims.history_for(db, claim_id)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Text:
    """Get the policy wording."""
    return Text(text=(DATA / "policy_wording.md").read_text(encoding="utf-8"))


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(db: Database) -> list[Handler]:
    """List the claims handlers."""
    rows = db.execute("SELECT record FROM handlers ORDER BY handler_id")
    return [Handler(**json.loads(row["record"])) for row in rows]


@app.post("/api/claims/{claim_id}/start", operation_id="start_run")
def start_run(claim_id: str, db: Database) -> Claim:
    """Start work on a waiting claim."""
    rules.move(db, claim_id, "waiting", "in_progress")
    return claims.one_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/fail", operation_id="fail_run")
def fail_run(claim_id: str, db: Database) -> Claim:
    """Put a claim in progress back to waiting."""
    rules.move(db, claim_id, "in_progress", "waiting")
    return claims.one_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, decision: DecisionInput, db: Database) -> Claim:
    """Record the decision on a claim in progress."""
    rules.decide(db, claim_id, decision)
    return claims.one_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: PaymentInput, db: Database) -> Claim:
    """Pay the approved payout on a claim."""
    rules.pay(db, claim_id, payment.amount)
    return claims.one_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off")
def sign_off(claim_id: str, by: SignOffInput, db: Database) -> Claim:
    """Sign off a payout over the limit and pay it."""
    rules.sign_off(db, claim_id, by.handler_id)
    return claims.one_claim(db, claim_id)
