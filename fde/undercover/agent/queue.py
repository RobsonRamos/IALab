"""The UnderCover Agent's queue agent, which plans the run and hands out claims."""

import json
from collections.abc import Callable
from typing import Literal, TypedDict
from uuid import uuid4

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool, tool

from agent.main import Refused, instructions, model, request, retry
from agent.main import work_claim as work_one

MAX_NUDGES = 2
FIXED_GRAPH_STEPS = 20
GRAPH_STEPS_PER_CLAIM = 8
NUDGE = (
    "The run isn't finished yet. Carry on with the to-do list, "
    "then call finish_run with your summary."
)


class TodoItem(TypedDict):
    content: str
    status: Literal["pending", "in_progress", "done", "left_for_handler"]


def queue_tools(
    run_id: int, claim_model: Callable[[], BaseChatModel], report: Callable[[str], None]
) -> list[BaseTool]:
    """Return the queue agent's tools, which act only on this run."""

    @tool
    def list_waiting_claims() -> str:
        """List the waiting claims, and how many more this run may work."""
        run = request("GET", "/runs/current")
        waiting = [
            {
                key: claim[key]
                for key in ("claim_id", "claim_type", "summary", "attempts")
            }
            for claim in request("GET", "/claims")
            if claim["status"] == "waiting"
        ]
        room = run["cap"] - run["claims_worked"]
        return json.dumps({"room_in_this_run": room, "waiting": waiting})

    @tool
    def write_todos(todos: list[TodoItem]) -> str:
        """Replace the run's to-do list, which the claims team watches."""
        try:
            request("POST", f"/runs/{run_id}/todos", {"todos": todos})
        except Refused as refusal:
            return f"Refused: {refusal}"
        return "Saved."

    @tool
    def work_claim(claim_id: str) -> str:
        """Hand one claim to a colleague who works it and reports back in a line."""
        line = work_one(claim_id, run_id, claim_model())
        report(line)
        return line

    @tool
    def finish_run(summary: str) -> str:
        """Finish the run with a short summary for the claims team."""
        try:
            request("POST", f"/runs/{run_id}/finish", {"summary": summary})
        except Refused as refusal:
            return f"Refused: {refusal}"
        return "The run is finished."

    return [list_waiting_claims, write_todos, work_claim, finish_run]


def run_queue(
    cap: int,
    llm: BaseChatModel | None = None,
    claim_model: Callable[[], BaseChatModel] | None = None,
    report: Callable[[str], None] = print,
) -> bool:
    """Run the queue agent over at most cap claims, and return whether it finished."""
    run_id = request("POST", "/runs", {"cap": cap})["run_id"]
    agent = create_agent(
        llm or model(),
        tools=queue_tools(run_id, claim_model or model, report),
        system_prompt=instructions("queue"),
        middleware=[retry()],
    )
    config: RunnableConfig = {
        "configurable": {"thread_id": str(uuid4())},
        "recursion_limit": FIXED_GRAPH_STEPS + GRAPH_STEPS_PER_CLAIM * cap,
    }
    messages: list = [
        {"role": "user", "content": f"Run the queue. This run's cap is {cap} claims."}
    ]
    try:
        for _ in range(MAX_NUDGES + 1):
            messages = agent.invoke({"messages": messages}, config=config)["messages"]
            run = request("GET", "/runs/current")
            if run["status"] == "finished":
                report(run["summary"])
                return True
            messages.append({"role": "user", "content": NUDGE})
    except Exception as error:
        report(f"The run stopped: {error}")
        request("POST", f"/runs/{run_id}/fail")
        return False
    report("The run stopped without finishing.")
    request("POST", f"/runs/{run_id}/fail")
    return False


def run_one(claim_id: str) -> bool:
    """Work one named claim in a run of its own, and return whether it was decided."""
    run_id = request("POST", "/runs", {"cap": 1})["run_id"]
    line = work_one(claim_id, run_id, model())
    print(line)
    try:
        request("POST", f"/runs/{run_id}/finish", {"summary": line})
    except Refused:
        request("POST", f"/runs/{run_id}/fail")
        return False
    return request("GET", f"/claims/{claim_id}")["decision"] is not None
