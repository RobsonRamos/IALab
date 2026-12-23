from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)
CLAIM = "/api/claims/CLM-1001"


def run_id():
    run = client.get("/api/runs/current").json()
    if not run or run["status"] != "running":
        run = client.post("/api/runs", json={"cap": 25}).json()
    return run["run_id"]


def start(claim_id="CLM-1001", run=None):
    body = {"run_id": run or run_id()}
    return client.post(f"/api/claims/{claim_id}/start", json=body)


def decide(decision="approve", payout=420.0):
    return client.post(
        f"{CLAIM}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reasons": "The airline canceled the flight.",
            "policy_section": "3. Trip Delay",
        },
    )


def pay(amount):
    return client.post(f"{CLAIM}/payment", json={"amount": amount})


def sign_off(handler_id="HND-01"):
    return client.post(f"{CLAIM}/sign-off", json={"handler_id": handler_id})


def claim():
    return client.get(CLAIM).json()


@pytest.fixture
def started():
    assert start().status_code == 200


def test_approval_at_the_limit_is_paid_at_once(started):
    assert claim()["status"] == "in_progress"
    assert decide(payout=1000.00).json()["status"] == "decided"
    assert pay(1000.00).json()["decision"]["paid_amount"] == 1000.00


def test_approval_over_the_limit_waits_for_sign_off(started):
    assert decide(payout=1000.01).json()["status"] == "waiting_for_sign_off"
    refused = pay(1000.01)
    assert refused.status_code == 409
    assert "sign-off" in refused.json()["detail"]
    assert claim()["decision"]["paid_amount"] is None

    signed = sign_off().json()
    assert signed["status"] == "decided"
    assert signed["decision"]["signed_off_by"] == "Dana Whitfield"
    assert signed["decision"]["paid_amount"] == 1000.01
    assert pay(1000.01).status_code == 409
    assert sign_off().status_code == 409


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_no_payment_without_an_approval(started, decision):
    assert decide(decision, 0).json()["status"] == "decided"
    assert pay(420).status_code == 409
    assert claim()["decision"]["paid_amount"] is None


def test_payment_matches_the_payout_and_happens_once(started):
    assert pay(420).status_code == 409
    decide()
    assert pay(421).status_code == 409
    assert pay(420).status_code == 200
    assert pay(420).status_code == 409


@pytest.mark.parametrize(
    ("decision", "payout"),
    [("approve", 0), ("decline", 5), ("refer", 5), ("approve", -1), ("maybe", 0)],
)
def test_invalid_decisions(started, decision, payout):
    assert decide(decision, payout).status_code == 422
    assert claim()["status"] == "in_progress"


def test_moves_that_are_not_allowed():
    assert decide().status_code == 409
    assert sign_off().status_code == 409
    assert client.post(f"{CLAIM}/fail").status_code == 409
    start()
    assert start().status_code == 409
    assert sign_off().status_code == 409
    decide()
    assert decide().status_code == 409
    assert start().status_code == 409
    assert client.post(f"{CLAIM}/fail").status_code == 409


def test_failed_run_goes_back_to_waiting(started):
    assert client.post(f"{CLAIM}/fail").json()["status"] == "waiting"


def test_unknown_handler_and_claim(started):
    decide(payout=2000)
    assert sign_off("HND-99").status_code == 404
    assert claim()["status"] == "waiting_for_sign_off"
    assert start("CLM-9999").status_code == 404


def test_handler_without_authority(started, monkeypatch):
    decide(payout=2000)
    monkeypatch.setattr("backend.rules.may_sign_off", lambda handler: False)
    assert sign_off().status_code == 409
    assert claim()["decision"]["paid_amount"] is None


def test_only_one_start_gets_through():
    run = run_id()
    with ThreadPoolExecutor(8) as pool:
        codes = list(
            pool.map(
                lambda _: start(run=run).status_code,
                range(8),
            )
        )
    assert sorted(codes) == [200] + [409] * 7


def test_request_bodies_have_no_optional_inputs():
    schemas = app.openapi()["components"]["schemas"]
    for name in ("DecisionInput", "PaymentInput", "SignOffInput", "StepInput"):
        assert set(schemas[name]["required"]) == set(schemas[name]["properties"])
