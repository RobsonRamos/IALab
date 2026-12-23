import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def new_run(cap=2):
    response = client.post("/api/runs", json={"cap": cap})
    assert response.status_code == 200
    return response.json()["run_id"]


def start(claim_id, run_id):
    return client.post(f"/api/claims/{claim_id}/start", json={"run_id": run_id})


def fail(claim_id):
    return client.post(f"/api/claims/{claim_id}/fail")


def refer(claim_id):
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": "refer",
            "payout": 0,
            "reasons": "Needs a person.",
            "policy_section": "Manual 2",
        },
    )


def claim(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()


def finish(run_id):
    return client.post(f"/api/runs/{run_id}/finish", json={"summary": "All done."})


def test_no_run_yet():
    assert client.get("/api/runs/current").json() is None


def test_cap_counts_claims():
    run_id = new_run(cap=2)
    assert start("CLM-1001", run_id).status_code == 200
    assert start("CLM-1002", run_id).status_code == 200
    refused = start("CLM-1003", run_id)
    assert refused.status_code == 409
    assert "cap of 2" in refused.json()["detail"]
    assert claim("CLM-1003")["status"] == "waiting"
    fail("CLM-1001")
    assert start("CLM-1001", run_id).status_code == 200
    assert client.get("/api/runs/current").json()["claims_worked"] == 2


def test_failures_go_back_then_to_a_handler():
    run_id = new_run()
    start("CLM-1001", run_id)
    assert fail("CLM-1001").json() | {} == fail_shape("waiting", 1)
    start("CLM-1001", run_id)
    assert fail("CLM-1001").json() | {} == fail_shape("left_for_handler", 2)
    assert start("CLM-1001", run_id).status_code == 409
    assert fail("CLM-1001").status_code == 409


def fail_shape(status, attempts):
    return claim("CLM-1001") | {"status": status, "attempts": attempts}


def test_decided_claim_cannot_fail_or_start():
    run_id = new_run()
    start("CLM-1001", run_id)
    refer("CLM-1001")
    assert fail("CLM-1001").status_code == 409
    assert start("CLM-1001", run_id).status_code == 409


def test_claim_needs_a_running_run():
    run_id = new_run()
    assert finish(run_id).status_code == 409
    client.post(f"/api/runs/{run_id}/fail")
    assert start("CLM-1001", run_id).status_code == 409
    assert start("CLM-1001", 999).status_code == 404


def test_new_run_ends_an_interrupted_one():
    first = new_run()
    start("CLM-1001", first)
    second = new_run()
    assert claim("CLM-1001") | {} == claim("CLM-1001") | {
        "status": "waiting",
        "attempts": 1,
    }
    current = client.get("/api/runs/current").json()
    assert current["run_id"] == second
    assert (
        client.post(f"/api/runs/{first}/finish", json={"summary": "x"}).status_code
        == 409
    )


def test_failing_a_run_recovers_its_claims():
    run_id = new_run()
    start("CLM-1001", run_id)
    assert client.post(f"/api/runs/{run_id}/fail").json()["status"] == "failed"
    assert claim("CLM-1001")["status"] == "waiting"


def test_finish_names_missed_claims():
    run_id = new_run(cap=2)
    start("CLM-1001", run_id)
    refer("CLM-1001")
    refused = finish(run_id)
    assert refused.status_code == 409
    assert "CLM-1002" in refused.json()["detail"]
    assert "CLM-1003" not in refused.json()["detail"]
    start("CLM-1002", run_id)
    assert finish(run_id).status_code == 409
    refer("CLM-1002")
    run = finish(run_id).json()
    assert run | {} == run | {"status": "finished", "summary": "All done."}
    assert run["finished_at"]


def test_finish_skips_claims_left_for_a_handler():
    run_id = new_run(cap=1)
    for _ in range(2):
        start("CLM-1001", run_id)
        fail("CLM-1001")
    with_room = new_run(cap=1)
    assert "CLM-1002" in finish(with_room).json()["detail"]


def test_todos_are_saved():
    run_id = new_run()
    todos = [
        {"content": "CLM-1001 trip delay", "status": "done"},
        {"content": "CLM-1002 baggage", "status": "left_for_handler"},
    ]
    saved = client.post(f"/api/runs/{run_id}/todos", json={"todos": todos})
    assert saved.json()["todos"] == todos
    assert client.get("/api/runs/current").json()["todos"] == todos
    bad = [{"content": "x", "status": "maybe"}]
    assert (
        client.post(f"/api/runs/{run_id}/todos", json={"todos": bad}).status_code == 422
    )


@pytest.mark.parametrize("cap", [0, -1])
def test_cap_must_be_positive(cap):
    assert client.post("/api/runs", json={"cap": cap}).status_code == 422
