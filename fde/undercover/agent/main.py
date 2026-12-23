"""The UnderCover Agent's claim agent, which works one claim from a clean start."""

import json
import os
from typing import Any, Literal
from urllib.parse import quote
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ModelRetryMiddleware
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage
from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://127.0.0.1:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
MAX_GRAPH_STEPS = 40
MODEL_TIMEOUT = 60
RETRY_DELAY = 1.0
OUTCOMES = {"approve": "approved", "decline": "declined", "refer": "referred"}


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


def ask(method: str, path: str, body: dict | None = None) -> str:
    """Call the backend for a tool, returning a refusal as text the model can read."""
    try:
        return json.dumps(request(method, path, body))
    except Refused as refusal:
        return f"Refused: {refusal}"


def document_tools() -> list[BaseTool]:
    """Return the tools that look things up in the wording and the manual."""

    @tool
    def list_sections() -> str:
        """List the numbered sections of the policy wording and the claims manual."""
        return ask("GET", "/documents")

    @tool
    def search_documents(query: str) -> str:
        """Find sections of the wording and the manual by a few key words."""
        return ask("GET", f"/documents/search?query={quote(query)}")

    @tool
    def read_section(document: Literal["wording", "manual"], number: int) -> str:
        """Read one numbered section of the policy wording or the claims manual."""
        return ask("GET", f"/documents/{document}/sections/{number}")

    return [list_sections, search_documents, read_section]


def claim_tools(claim_id: str) -> list[BaseTool]:
    """Return the tools that reach this claim and no other."""
    path = f"/claims/{claim_id}"

    @tool
    def get_claim() -> str:
        """Read the claim: the customer's story, the items and the documents."""
        return ask("GET", path)

    @tool
    def get_policy() -> str:
        """Read the customer's policy: the trip, the plan's limits and the add-ons."""
        return ask("GET", f"{path}/policy")

    @tool
    def get_claim_history() -> str:
        """Read the customer's earlier claims."""
        return ask("GET", f"{path}/history")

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
        return ask("POST", f"{path}/decision", body)

    @tool
    def pay_claim(amount: float) -> str:
        """Pay the customer the approved payout in US dollars."""
        return ask("POST", f"{path}/payment", {"amount": amount})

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


def retry() -> ModelRetryMiddleware:
    """Retry timeouts and provider errors, then let the failure through."""
    return ModelRetryMiddleware(on_failure="error", initial_delay=RETRY_DELAY)


def instructions(name: Literal["queue", "claim"]) -> str:
    """Return one set of the agent's instructions."""
    return request("GET", "/instructions")[name]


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


def work(claim_id: str, llm: BaseChatModel) -> None:
    """Let a claim agent work the claim, saving each step as it happens."""
    agent = create_agent(
        llm,
        tools=claim_tools(claim_id) + document_tools(),
        system_prompt=instructions("claim"),
        middleware=[retry()],
    )
    for update in agent.stream(
        {"messages": [{"role": "user", "content": f"Work claim {claim_id}."}]},
        config={
            "configurable": {"thread_id": str(uuid4())},
            "recursion_limit": MAX_GRAPH_STEPS,
        },
        stream_mode="updates",
    ):
        for node in update.values():
            for message in node["messages"]:
                save_message(claim_id, message)
    if not request("GET", f"/claims/{claim_id}")["decision"]:
        raise RuntimeError("The agent finished without a decision.")


def work_claim(claim_id: str, run_id: int, llm: BaseChatModel) -> str:
    """Work one claim in a run and report it in a line. Never raises for the claim."""
    try:
        request("POST", f"/claims/{claim_id}/start", {"run_id": run_id})
    except Refused as refusal:
        return f"{claim_id}: not started, {refusal}"
    try:
        work(claim_id, llm)
    except Exception as error:
        save_step(claim_id, "error", "run", str(error))
        claim = request("GET", f"/claims/{claim_id}")
        if claim["status"] != "in_progress":
            return f"{claim_id}: {outcome(claim)}, then stopped. {error}"
        claim = request("POST", f"/claims/{claim_id}/fail")
        then = (
            "left for a handler"
            if claim["status"] == "left_for_handler"
            else "back in the queue"
        )
        return f"{claim_id}: failed, {then}. {error}"
    return f"{claim_id}: {outcome(request('GET', f'/claims/{claim_id}'))}"
