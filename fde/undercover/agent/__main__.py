"""Work the queue, or one claim: uv run -m agent [CLM-1001]."""

import sys
from uuid import uuid4

from agent.main import request, run

OUTCOMES = {"approve": "approved", "decline": "declined", "refer": "referred"}


def outcome(claim: dict) -> str:
    """Describe a decided claim in a few words."""
    decision = claim["decision"]
    text = OUTCOMES[decision["decision"]]
    if decision["decision"] != "approve":
        return text
    if claim["status"] == "waiting_for_sign_off":
        payment = "waiting for sign-off"
    else:
        payment = "paid" if decision["paid_at"] else "not paid"
    return f"{text} ${decision['payout']:,.2f}, {payment}"


def work_claim(claim_id: str) -> bool:
    """Work one claim, print the result and return whether it succeeded."""
    try:
        run(claim_id, str(uuid4()))
    except Exception as error:
        print(f"{claim_id}: failed, {error}", flush=True)
        return False
    print(f"{claim_id}: {outcome(request('GET', f'/claims/{claim_id}'))}", flush=True)
    return True


def main(claim_ids: list[str]) -> int:
    """Work the named claims, or every waiting claim, and return the exit code."""
    for claim_id in claim_ids:
        if request("GET", f"/claims/{claim_id}")["status"] == "in_progress":
            request("POST", f"/claims/{claim_id}/fail")
    waiting = [
        c["claim_id"] for c in request("GET", "/claims") if c["status"] == "waiting"
    ]
    results = [work_claim(claim_id) for claim_id in claim_ids or waiting]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
