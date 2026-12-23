import sys

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from backend.db import connect
from backend.main import app
from backend.seed import seed, seed_if_empty

client = TestClient(app)

opened: list[str] = []
sys.addaudithook(
    lambda event, args: opened.append(str(args[0])) if event == "open" else None
)


def test_queue():
    claims = client.get("/api/claims").json()
    assert [claim["claim_id"] for claim in claims] == [
        f"CLM-{number}" for number in range(1001, 1026)
    ]
    assert {claim["status"] for claim in claims} == {"waiting"}
    assert claims[0]["customer_name"] == "Maya Patel"


def test_claim():
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["decision"] is None


@pytest.mark.parametrize("path", ["", "/policy", "/history"])
def test_unknown_claim(path):
    assert client.get(f"/api/claims/CLM-9999{path}").status_code == 404


def test_policy():
    policy = client.get("/api/claims/CLM-1001/policy").json()
    assert policy["plan"]["name"] == "UnderCover Premium"
    assert policy["plan"]["trip_delay_max"] == 800
    assert policy["trip"]["returns_on"] == "2026-06-18"


def test_history_has_no_contact_details():
    history = client.get("/api/claims/CLM-1001/history").json()
    assert set(history) == {"customer_since", "previous_claims"}
    assert history["previous_claims"][0]["claim_id"] == "CLM-0412"


def test_handlers():
    names = [handler["name"] for handler in client.get("/api/handlers").json()]
    assert names == ["Dana Whitfield", "Marcus Oyelaran", "Priya Raman"]


def test_seed_replaces_a_pilot_database():
    with connect() as db:
        db.execute("DROP TABLE runs")
    seed_if_empty()
    assert client.get("/api/runs/current").json() is None


def test_seed_resets_a_changed_claim():
    with connect() as db:
        db.execute("UPDATE claims SET status = 'decided'")
    seed_if_empty()
    assert client.get("/api/claims/CLM-1001").json()["status"] == "decided"
    assert seed() == 25
    assert client.get("/api/claims/CLM-1001").json()["status"] == "waiting"


def test_first_start_seeds(tmp_path, monkeypatch):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "new.db"))
    with TestClient(app) as started:
        assert len(started.get("/api/claims").json()) == 25


def test_seeding_never_opens_the_evals():
    opened.clear()
    seed()
    assert any("claims.json" in path for path in opened)
    assert not [path for path in opened if "evals" in path]


def test_every_operation_is_described():
    routes = [route for route in app.routes if isinstance(route, APIRoute)]
    assert routes
    for route in routes:
        assert route.operation_id
        assert route.description
        assert "\n" not in route.description
        for param in route.dependant.path_params + route.dependant.query_params:
            assert param.field_info.is_required()
