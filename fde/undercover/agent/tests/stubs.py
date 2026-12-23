"""Scripted chat models, so tests never call a real model."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


class BrokenModel(StubModel):
    """A chat model whose provider always fails."""

    def _generate(self, *args, **kwargs):
        raise TimeoutError("The model timed out.")


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": name}])


def decision(kind, payout):
    return call(
        "record_decision",
        reasons="The wording says so.",
        policy_section="Wording 3",
        decision=kind,
        payout=payout,
    )


def stub(*replies, last="Done."):
    return StubModel(messages=iter([*replies, AIMessage(content=last)]))


def broken():
    return BrokenModel(messages=iter([]))
