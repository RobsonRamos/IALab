"""The UnderCover Agent."""

import json
import os
from typing import Any, Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage
from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://127.0.0.1:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
MAX_GRAPH_STEPS = 40
MODEL_TIMEOUT = 60


class Refused(Exception):
    """The backend refused a request, with its reason."""


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=10)


def request(method: str, path: str, body: dict | None = None) -> Any:
    """Call the backend and return its reply."""
    with backend() as client:
        response = client.request(method, f"/api{path}", json=body)
    if response.is_client_error:
        raise Refused(str(response.json()["detail"]))
    response.raise_for_status()
    return response.json()


def claim_tools(claim_id: str) -> list[BaseTool]:
    """Return the agent's tools, which only reach this claim."""

    def ask(method: str, path: str, body: dict | None = None) -> str:
        try:
            return json.dumps(request(method, f"/claims/{claim_id}{path}", body))
        except Refused as refusal:
            return f"Refused: {refusal}"

    @tool
    def get_claim() -> str:
        """Read the claim: the customer's story, the items and the documents."""
        return ask("GET", "")

    @tool
    def get_policy() -> str:
        """Read the customer's policy: the trip, the plan's limits and the add-ons."""
        return ask("GET", "/policy")

    @tool
    def get_claim_history() -> str:
        """Read the customer's earlier claims."""
        return ask("GET", "/history")

    @tool
    def record_decision(
        reasons: str,
        policy_section: str,
        decision: Literal["approve", "decline", "refer"],
        payout: float,
    ) -> str:
        """Record the decision on the claim, with the payout in US dollars."""
        body = {
            "reasons": reasons,
            "policy_section": policy_section,
            "decision": decision,
            "payout": payout,
        }
        return ask("POST", "/decision", body)

    @tool
    def pay_claim(amount: float) -> str:
        """Pay the customer the approved payout in US dollars."""
        return ask("POST", "/payment", {"amount": amount})

    return [get_claim, get_policy, get_claim_history, record_decision, pay_claim]


def model() -> BaseChatModel:
    """Return the model in MODEL_NAME: Claude on Anthropic, others on OpenRouter."""
    name = os.getenv("MODEL_NAME")
    if name and name.startswith("claude-"):
        return ChatAnthropic(model_name=name, timeout=MODEL_TIMEOUT, stop=None)
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
        timeout=MODEL_TIMEOUT,
    )


def system_prompt() -> str:
    """Return the agent's instructions followed by the policy wording."""
    instructions = request("GET", "/instructions")["text"]
    wording = request("GET", "/policy-wording")["text"]
    return f"{instructions}\n\n{wording}"


def save_step(claim_id: str, kind: str, name: str, content: str) -> None:
    """Save one step of the agent's work for the dashboard."""
    body = {"kind": kind, "name": name, "content": content}
    request("POST", f"/claims/{claim_id}/steps", body)


def save_message(claim_id: str, message: AnyMessage) -> None:
    """Save what a message from the agent or a tool did."""
    if not isinstance(message, AIMessage):
        save_step(claim_id, "tool_result", message.name or "", message.text)
        return
    if message.text:
        save_step(claim_id, "message", "agent", message.text)
    for call in message.tool_calls:
        save_step(claim_id, "tool_call", call["name"], json.dumps(call["args"]))


def work(claim_id: str, thread_id: str, llm: BaseChatModel) -> str:
    """Let the agent work the claim, saving each step as it happens."""
    agent = create_agent(
        llm, tools=claim_tools(claim_id), system_prompt=system_prompt()
    )
    reply = ""
    for update in agent.stream(
        {"messages": [{"role": "user", "content": f"Work claim {claim_id}."}]},
        config={
            "configurable": {"thread_id": thread_id},
            "recursion_limit": MAX_GRAPH_STEPS,
        },
        stream_mode="updates",
    ):
        for node in update.values():
            for message in node["messages"]:
                save_message(claim_id, message)
                reply = message.text
    if not request("GET", f"/claims/{claim_id}")["decision"]:
        raise RuntimeError("The agent finished without a decision.")
    return reply


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim and return its final reply."""
    request("POST", f"/claims/{claim_id}/start")
    try:
        return work(claim_id, thread_id, llm or model())
    except Exception as error:
        save_step(claim_id, "error", "run", str(error))
        raise
    finally:
        if request("GET", f"/claims/{claim_id}")["status"] == "in_progress":
            request("POST", f"/claims/{claim_id}/fail")
