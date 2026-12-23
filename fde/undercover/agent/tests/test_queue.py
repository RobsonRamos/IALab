import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agent import __main__ as cli
from agent import queue
from agent.tests.stubs import StubModel, broken, call, decision, stub
from backend.main import app

client = TestClient(app)


def claim(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()


def current():
    return client.get("/api/runs/current").json()


def todo(content, status):
    return {"content": content, "status": status}


def finish(summary="Two claims referred."):
    return call("finish_run", summary=summary)


def models(*stubs):
    remaining = iter(stubs)
    return lambda: next(remaining)


@pytest.fixture
def lines():
    return []


def test_capped_run_plans_works_and_summarizes(lines, monkeypatch):
    saved = []
    original = queue.request

    def spy(method, path, body=None):
        if body and path.endswith("/todos"):
            saved.append(body["todos"])
        return original(method, path, body)

    monkeypatch.setattr(queue, "request", spy)
    plan = [todo("CLM-1001", "pending"), todo("CLM-1002", "pending")]
    done = [todo("CLM-1001", "done"), todo("CLM-1002", "done")]
    llm = stub(
        call("list_waiting_claims"),
        call("write_todos", todos=plan),
        call("work_claim", claim_id="CLM-1001"),
        call("work_claim", claim_id="CLM-1002"),
        call("write_todos", todos=done),
        finish(),
    )
    claims = models(
        stub(decision("refer", 0)),
        stub(decision("approve", 100), call("pay_claim", amount=100)),
    )
    assert queue.run_queue(2, llm, claims, lines.append)
    assert lines == [
        "CLM-1001: referred",
        "CLM-1002: approved $100.00, paid",
        "Two claims referred.",
    ]
    assert saved == [plan, done]
    run = current()
    assert run | {} == run | {"status": "finished", "todos": done, "claims_worked": 2}
    assert claim("CLM-1003")["status"] == "waiting"


def test_failed_claims_are_retried_then_left_for_a_handler(lines):
    llm = stub(
        call("work_claim", claim_id="CLM-1001"),
        call("work_claim", claim_id="CLM-1002"),
        call("work_claim", claim_id="CLM-1001"),
        call("work_claim", claim_id="CLM-1002"),
        finish("One referred, one left for a handler."),
    )
    claims = models(stub(), broken(), stub(decision("refer", 0)), broken())
    assert queue.run_queue(2, llm, claims, lines.append)
    assert lines[0].startswith("CLM-1001: failed, back in the queue.")
    assert lines[1].startswith("CLM-1002: failed, back in the queue.")
    assert lines[2] == "CLM-1001: referred"
    assert lines[3].startswith("CLM-1002: failed, left for a handler.")
    assert claim("CLM-1002")["status"] == "left_for_handler"
    assert current()["status"] == "finished"


def test_finishing_early_is_refused_with_the_missed_claim(lines, monkeypatch):
    refusals = []
    original = queue.request

    def spy(method, path, body=None):
        try:
            return original(method, path, body)
        except queue.Refused as refusal:
            refusals.append(str(refusal))
            raise

    monkeypatch.setattr(queue, "request", spy)
    llm = stub(
        call("work_claim", claim_id="CLM-1001"),
        finish("Too soon."),
        call("work_claim", claim_id="CLM-1002"),
        finish(),
    )
    claims = models(stub(decision("refer", 0)), stub(decision("refer", 0)))
    assert queue.run_queue(2, llm, claims, lines.append)
    assert refusals == ["These waiting claims still fit in this run: CLM-1002."]
    assert current()["summary"] == "Two claims referred."


def test_agent_that_stops_is_nudged_then_the_run_fails(lines):
    replies = [AIMessage(content="All done, I think.")] * 3
    llm = StubModel(messages=iter(replies))
    assert not queue.run_queue(2, llm, models(), lines.append)
    assert lines == ["The run stopped without finishing."]
    assert current()["status"] == "failed"


def test_nudged_agent_carries_on(lines):
    llm = StubModel(
        messages=iter(
            [
                AIMessage(content="Taking a break."),
                call("work_claim", claim_id="CLM-1001"),
                finish("One claim referred."),
                AIMessage(content="Finished."),
            ]
        )
    )
    assert queue.run_queue(1, llm, models(stub(decision("refer", 0))), lines.append)
    assert lines == ["CLM-1001: referred", "One claim referred."]


def test_model_failure_fails_the_run(lines):
    assert not queue.run_queue(2, broken(), models(), lines.append)
    assert lines == ["The run stopped: The model timed out."]
    assert current()["status"] == "failed"


def test_waiting_claims_tool_shows_the_room_left():
    run_id = client.post("/api/runs", json={"cap": 3}).json()["run_id"]
    tools = {tool.name: tool for tool in queue.queue_tools(run_id, models(), print)}
    found = tools["list_waiting_claims"].invoke({})
    assert '"room_in_this_run": 3' in found
    assert found.count("CLM-") == 25


def test_todos_on_an_ended_run_are_refused():
    run_id = client.post("/api/runs", json={"cap": 3}).json()["run_id"]
    client.post(f"/api/runs/{run_id}/fail")
    tools = {tool.name: tool for tool in queue.queue_tools(run_id, models(), print)}
    reply = tools["write_todos"].invoke({"todos": [todo("CLM-1001", "pending")]})
    assert reply == f"Refused: Run {run_id} has already ended."


def test_command_line_works_one_claim(monkeypatch, capsys):
    monkeypatch.setattr(queue, "model", lambda: stub(decision("approve", 1500)))
    assert cli.main(["CLM-1001"]) == 0
    assert (
        capsys.readouterr().out
        == "CLM-1001: approved $1,500.00, waiting for sign-off\n"
    )
    assert current()["status"] == "finished"


def test_command_line_reports_a_failed_claim(monkeypatch, capsys):
    monkeypatch.setattr(queue, "model", stub)
    assert cli.main(["CLM-1001"]) == 1
    assert capsys.readouterr().out.startswith("CLM-1001: failed, back in the queue.")
    assert current()["status"] == "failed"


def test_command_line_caps_the_queue(monkeypatch, capsys):
    llm = stub(call("work_claim", claim_id="CLM-1001"), finish("One referred."))
    monkeypatch.setattr(queue, "model", models(llm, stub(decision("refer", 0))))
    assert cli.main(["--cap", "1"]) == 0
    assert capsys.readouterr().out == "CLM-1001: referred\nOne referred.\n"
    assert current()["cap"] == 1
