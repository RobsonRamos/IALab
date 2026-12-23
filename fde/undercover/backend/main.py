"""The UnderCover backend."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from backend import claims, documents, rules, runs
from backend.db import Database
from backend.models import (
    Claim,
    ClaimSummary,
    DecisionInput,
    FinishInput,
    Handler,
    History,
    Instructions,
    PaymentInput,
    Policy,
    Run,
    RunInput,
    Section,
    SectionMatch,
    SectionTitle,
    SignOffInput,
    StartInput,
    Step,
    StepInput,
    TodosInput,
)
from backend.seed import seed_if_empty

INSTRUCTIONS = Path(__file__).parent / "instructions"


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


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Instructions:
    """Get the agent's instructions for running the queue and working a claim."""
    return Instructions(
        queue=(INSTRUCTIONS / "queue.md").read_text(encoding="utf-8"),
        claim=(INSTRUCTIONS / "claim.md").read_text(encoding="utf-8"),
    )


@app.get("/api/documents", operation_id="list_sections")
def list_sections() -> list[SectionTitle]:
    """List the sections of the policy wording and the claims manual."""
    return [SectionTitle(**section.model_dump()) for section in documents.sections()]


@app.get("/api/documents/search", operation_id="search_documents")
def search_documents(query: str) -> list[SectionMatch]:
    """Find the sections of the wording and the manual that match some words."""
    return documents.search(query)


@app.get("/api/documents/{document}/sections/{number}", operation_id="read_section")
def read_section(document: str, number: int) -> Section:
    """Read one section of the policy wording or the claims manual."""
    return documents.section(document, number)


@app.post("/api/runs", operation_id="start_queue_run")
def start_queue_run(run: RunInput, db: Database) -> Run:
    """Start a run over the queue, capped at a number of claims."""
    return runs.one_run(db, runs.start(db, run.cap))


@app.get("/api/runs/current", operation_id="get_current_run")
def get_current_run(db: Database) -> Run | None:
    """Get the latest run, with its to-do list."""
    return runs.current(db)


@app.post("/api/runs/{run_id}/todos", operation_id="save_todos")
def save_todos(run_id: int, todos: TodosInput, db: Database) -> Run:
    """Replace a run's to-do list."""
    runs.save_todos(db, run_id, todos.todos)
    return runs.one_run(db, run_id)


@app.post("/api/runs/{run_id}/finish", operation_id="finish_run")
def finish_run(run_id: int, finish: FinishInput, db: Database) -> Run:
    """Finish a run with a summary, once no claim within its cap was missed."""
    runs.finish(db, run_id, finish.summary)
    return runs.one_run(db, run_id)


@app.post("/api/runs/{run_id}/fail", operation_id="fail_queue_run")
def fail_queue_run(run_id: int, db: Database) -> Run:
    """End a run as failed and put back the claims it left in progress."""
    runs.fail_run(db, run_id)
    return runs.one_run(db, run_id)


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(db: Database) -> list[Handler]:
    """List the claims handlers."""
    rows = db.execute("SELECT record FROM handlers ORDER BY handler_id")
    return [Handler(**json.loads(row["record"])) for row in rows]


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, start: StartInput, db: Database) -> Claim:
    """Start work on a waiting claim within a run."""
    runs.start_claim(db, claim_id, start.run_id)
    return claims.one_claim(db, claim_id)


@app.post("/api/claims/{claim_id}/fail", operation_id="fail_claim")
def fail_claim(claim_id: str, db: Database) -> Claim:
    """Count a failed attempt on a claim in progress."""
    runs.fail_claim(db, claim_id)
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


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: StepInput, db: Database) -> Step:
    """Save one step of the agent's work on a claim."""
    claims.claim_row(db, claim_id)
    row = db.execute(
        "INSERT INTO steps (claim_id, kind, name, content, created_at)"
        " VALUES (?, ?, ?, ?, ?) RETURNING *",
        [claim_id, step.kind, step.name, step.content, rules.now()],
    ).fetchone()
    return Step(**dict(row))


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str, db: Database) -> list[Step]:
    """List the agent's steps on a claim, oldest first."""
    claims.claim_row(db, claim_id)
    rows = db.execute(
        "SELECT * FROM steps WHERE claim_id = ? ORDER BY step_id", [claim_id]
    )
    return [Step(**dict(row)) for row in rows]
