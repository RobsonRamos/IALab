import json

import pytest
from fastapi.testclient import TestClient
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI

from agent import main
from agent.tests.stubs import broken, call, decision, stub
from backend.main import app

client = TestClient(app)


def claim(claim_id="CLM-1001"):
    return client.get(f"/api/claims/{claim_id}").json()


def steps(claim_id="CLM-1001"):
    return client.get(f"/api/claims/{claim_id}/steps").json()


@pytest.fixture
def run_id():
    return client.post("/api/runs", json={"cap": 25}).json()["run_id"]


def test_approval_is_paid_after_reading_a_section(run_id):
    llm = stub(
        call("get_claim"),
        call("get_policy"),
        call("get_claim_history"),
        call("search_documents", query="trip delay meals"),
        call("read_section", document="manual", number=10),
        decision("approve", 420),
        call("pay_claim", amount=420),
    )
    assert (
        main.work_claim("CLM-1001", run_id, llm) == "CLM-1001: approved $420.00, paid"
    )
    assert claim()["decision"]["paid_amount"] == 420
    saved = steps()
    assert len(saved) == 15
    assert json.loads(saved[1]["content"])["claim_id"] == "CLM-1001"
    read = [step for step in saved if step["name"] == "read_section"]
    assert json.loads(read[0]["content"]) == {"document": "manual", "number": 10}
    assert "$35 per traveler" in read[1]["content"]
    assert saved[-1] == saved[-1] | {"kind": "message", "content": "Done."}


def test_large_payout_waits_for_sign_off(run_id):
    llm = stub(decision("approve", 1500), call("pay_claim", amount=1500))
    line = main.work_claim("CLM-1001", run_id, llm)
    assert line == "CLM-1001: approved $1,500.00, waiting for sign-off"
    assert claim()["decision"]["paid_amount"] is None
    assert "sign-off" in steps()[-2]["content"]


@pytest.mark.parametrize(
    ("kind", "said"), [("decline", "declined"), ("refer", "referred")]
)
def test_decline_and_refer(kind, said, run_id):
    line = main.work_claim("CLM-1001", run_id, stub(decision(kind, 0)))
    assert line == f"CLM-1001: {said}"


def test_agent_can_correct_a_refused_decision(run_id):
    main.work_claim(
        "CLM-1001", run_id, stub(decision("decline", 50), decision("decline", 0))
    )
    assert "payout of zero" in steps()[1]["content"]
    assert claim()["decision"]["decision"] == "decline"


def test_no_decision_fails_and_keeps_the_steps(run_id):
    line = main.work_claim("CLM-1001", run_id, stub(call("get_claim")))
    assert line.startswith("CLM-1001: failed, back in the queue.")
    assert "without a decision" in line
    assert claim() | {} == claim() | {"status": "waiting", "attempts": 1}
    assert steps()[-1]["kind"] == "error"
    main.work_claim("CLM-1001", run_id, stub(decision("refer", 0)))
    kinds = [step["kind"] for step in steps()]
    assert kinds.count("error") == 1
    assert kinds[-1] == "message"


def test_model_failure_twice_leaves_it_for_a_handler(run_id):
    first = main.work_claim("CLM-1001", run_id, broken())
    assert first.startswith("CLM-1001: failed, back in the queue.")
    assert "timed out" in first
    second = main.work_claim("CLM-1001", run_id, broken())
    assert second.startswith("CLM-1001: failed, left for a handler.")
    assert claim()["status"] == "left_for_handler"


def test_claim_that_cannot_start_is_reported(run_id):
    main.work_claim("CLM-1001", run_id, stub(decision("refer", 0)))
    line = main.work_claim("CLM-1001", run_id, stub())
    assert line == "CLM-1001: not started, CLM-1001 is decided, so it can't start."


def test_failure_after_a_decision_keeps_the_decision(run_id, monkeypatch):
    original = main.save_message

    def fail_after_paying(claim_id, message):
        original(claim_id, message)
        if message.name == "pay_claim":
            raise ConnectionError("The backend went away.")

    monkeypatch.setattr(main, "save_message", fail_after_paying)
    llm = stub(decision("approve", 100), call("pay_claim", amount=100))
    line = main.work_claim("CLM-1001", run_id, llm)
    assert line.startswith("CLM-1001: approved $100.00, paid, then stopped.")
    assert claim() | {} == claim() | {"status": "decided", "attempts": 0}


def test_steps_are_saved_during_the_run(run_id, monkeypatch):
    seen = []
    original = main.request

    def spy(method, path, body=None):
        if path.endswith("/decision"):
            seen.extend(steps())
        return original(method, path, body)

    monkeypatch.setattr(main, "request", spy)
    main.work_claim("CLM-1001", run_id, stub(call("get_claim"), decision("refer", 0)))
    assert [step["name"] for step in seen] == [
        "get_claim",
        "get_claim",
        "record_decision",
    ]


def test_tools_reach_one_claim_and_never_sign_off():
    claim_tools = {tool.name: tool for tool in main.claim_tools("CLM-1001")}
    assert set(claim_tools) == {
        "get_claim",
        "get_policy",
        "get_claim_history",
        "record_decision",
        "pay_claim",
    }
    assert not any("claim_id" in tool.args for tool in claim_tools.values())
    documents = {tool.name for tool in main.document_tools()}
    assert documents == {"list_sections", "search_documents", "read_section"}


def test_search_tool_finds_sections():
    search = {tool.name: tool for tool in main.document_tools()}["search_documents"]
    found = json.loads(search.invoke({"query": "wild animals & monkeys"}))
    assert found[0]["title"] == "Interpretation notes"


def test_prompt_holds_the_claim_instructions_and_no_wording():
    prompt = main.instructions("claim")
    assert prompt.startswith("# Working a claim")
    assert "Policy Wording" not in prompt


def test_default_model(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    llm = main.model()
    assert isinstance(llm, ChatOpenAI)
    assert llm.model_name == "deepseek/deepseek-v4.1-flash"
    assert llm.reasoning_effort == "low"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    llm = main.model()
    assert isinstance(llm, ChatOpenAI)
    assert llm.model_name == "openrouter/free"


def test_claude_models_run_on_anthropic(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("MODEL_NAME", "claude-opus-5-5")
    llm = main.model()
    assert isinstance(llm, ChatAnthropic)
    assert llm.model == "claude-opus-5-5"
