import json

import pytest
from fastapi.testclient import TestClient
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI

from agent import __main__ as cli
from agent import main
from backend.main import app

client = TestClient(app)


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": name}])


def decision(kind, payout):
    return call(
        "record_decision",
        reasons="The wording says so.",
        policy_section="3. Trip Delay",
        decision=kind,
        payout=payout,
    )


def stub(*replies):
    return StubModel(messages=iter([*replies, AIMessage(content="Done.")]))


def claim(claim_id="CLM-1001"):
    return client.get(f"/api/claims/{claim_id}").json()


def steps(claim_id="CLM-1001"):
    return client.get(f"/api/claims/{claim_id}/steps").json()


@pytest.fixture(autouse=True)
def api(monkeypatch):
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))


def test_approval_is_paid():
    llm = stub(
        call("get_claim"),
        call("get_policy"),
        call("get_claim_history"),
        decision("approve", 420),
        call("pay_claim", amount=420),
    )
    assert main.run("CLM-1001", "thread-1", llm) == "Done."
    assert claim()["status"] == "decided"
    assert claim()["decision"]["paid_amount"] == 420
    saved = steps()
    assert len(saved) == 11
    assert [saved[0]["kind"], saved[1]["kind"]] == ["tool_call", "tool_result"]
    assert json.loads(saved[1]["content"])["claim_id"] == "CLM-1001"
    assert saved[-1] == saved[-1] | {"kind": "message", "content": "Done."}


def test_large_payout_stays_unpaid_when_the_agent_tries_to_pay():
    llm = stub(decision("approve", 1500), call("pay_claim", amount=1500))
    main.run("CLM-1001", "thread-1", llm)
    assert claim()["status"] == "waiting_for_sign_off"
    assert claim()["decision"]["paid_amount"] is None
    assert "sign-off" in steps()[-2]["content"]


@pytest.mark.parametrize("kind", ["decline", "refer"])
def test_decline_and_refer(kind):
    main.run("CLM-1001", "thread-1", stub(decision(kind, 0)))
    assert claim()["status"] == "decided"
    assert claim()["decision"]["decision"] == kind


def test_agent_can_correct_a_refused_decision():
    main.run(
        "CLM-1001", "thread-1", stub(decision("decline", 50), decision("decline", 0))
    )
    assert "payout of zero" in steps()[1]["content"]
    assert claim()["decision"]["decision"] == "decline"


def test_run_without_a_decision_fails():
    with pytest.raises(RuntimeError, match="without a decision"):
        main.run("CLM-1001", "thread-1", stub())
    assert claim()["status"] == "waiting"
    assert steps()[-1]["kind"] == "error"
    main.run("CLM-1001", "thread-2", stub(decision("refer", 0)))
    assert "error" not in [step["kind"] for step in steps()]


def test_steps_are_saved_during_the_run(monkeypatch):
    seen = []
    original = main.request

    def spy(method, path, body=None):
        if path.endswith("/decision"):
            seen.extend(steps())
        return original(method, path, body)

    monkeypatch.setattr(main, "request", spy)
    main.run("CLM-1001", "thread-1", stub(call("get_claim"), decision("refer", 0)))
    assert [step["name"] for step in seen] == [
        "get_claim",
        "get_claim",
        "record_decision",
    ]


def test_tools_are_tied_to_one_claim():
    tools = {tool.name: tool for tool in main.claim_tools("CLM-1001")}
    assert set(tools) == {
        "get_claim",
        "get_policy",
        "get_claim_history",
        "record_decision",
        "pay_claim",
    }
    assert not any("claim_id" in tool.args for tool in tools.values())


def test_system_prompt_holds_instructions_and_wording():
    prompt = main.system_prompt()
    assert prompt.startswith("# UnderCover Agent")
    assert "Policy Wording" in prompt


def test_queue_carries_on_after_a_failed_run(monkeypatch, capsys):
    monkeypatch.setattr(
        main,
        "model",
        lambda: stub(
            *(
                []
                if claim("CLM-1001")["status"] == "in_progress"
                else [decision("refer", 0)]
            )
        ),
    )
    assert cli.main([]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 25
    assert lines[0].startswith("CLM-1001: failed")
    assert lines[1] == "CLM-1002: referred"
    assert claim("CLM-1001")["status"] == "waiting"
    assert claim("CLM-1025")["status"] == "decided"


def test_named_claim_restarts_a_stopped_run(monkeypatch, capsys):
    client.post("/api/claims/CLM-1001/start")
    monkeypatch.setattr(main, "model", lambda: stub(decision("approve", 1500)))
    assert cli.main(["CLM-1001"]) == 0
    assert (
        capsys.readouterr().out
        == "CLM-1001: approved $1,500.00, waiting for sign-off\n"
    )


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    llm = main.model()
    assert isinstance(llm, ChatOpenAI)
    assert llm.model_name == "openai/gpt-6-luna"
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
