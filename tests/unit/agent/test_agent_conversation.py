"""Conversations: one answer after the other on an episode that stays open."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from rlgym_agent import NOT_EXECUTED, ConversationRunner, not_executed, open_calls
from rlgym_agent.engine import ControlSignal, MemorySink
from rlgym_core import EpisodeConfig, GymRef, Message, ModelConfig, ModelResponse, TaskDefinition, ToolCall
from rlgym_envruntime import EnvManager, GymPackage, GymRegistry
from rlgym_providers import FatalModelError

FAULTY_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "gyms" / "faulty"


def note(title: str, call_id: str = "c1") -> Message:
    return Message(role="assistant", tool_calls=[ToolCall(id=call_id, name="create_note", arguments={"title": title})])


class Replies:
    """Gives the prepared replies in order and keeps what it was sent."""

    def __init__(self, *replies: Message | Exception) -> None:
        self.config = ModelConfig(id="m", display_name="Prepared replies", provider="openai_compatible", model_identifier="prepared")
        self.replies = list(replies)
        self.seen: list[list[Message]] = []

    async def generate(self, messages: list[Message], tools: Any, params: Any) -> ModelResponse:
        self.seen.append(list(messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return ModelResponse(message=reply)


class StopAfter:
    def __init__(self, polls: int) -> None:
        self.left = polls

    async def poll(self) -> ControlSignal:
        self.left -= 1
        return ControlSignal.cancel if self.left < 0 else ControlSignal.none


@pytest.fixture
def env(tmp_path: Path) -> Any:
    registry = GymRegistry(None, None)
    registry.add(GymPackage.load(FAULTY_DIR, trusted=True))
    env = EnvManager(tmp_path, registry).create("faulty")
    env.reset(episode_config=EpisodeConfig(enable_submit_tool=False))
    yield env
    env.release()


@pytest.fixture
def answer(env: Any) -> Callable[..., Any]:
    """Says something and returns ``(outcome, history, adapter)``; the history carries on from call to call."""
    history: list[Message] = []

    async def send(text: str, *replies: Message | Exception, control: Any = None, **limits: int) -> Any:
        history.append(Message(role="user", content=text))
        adapter = Replies(*replies)
        task = TaskDefinition(name="Chat", gym=GymRef(id="faulty"), system_message="Keep the notes.", user_prompt="-", limits=limits)

        async def remember(message: Message) -> None:
            history.append(message)

        runner = ConversationRunner(env=env, adapter=adapter, task=task, model=adapter.config, sink=MemorySink(), remember=remember, control=control)
        return await runner.respond(history), history, adapter

    return send


async def test_the_next_answer_sees_the_whole_conversation_and_the_changed_database(answer: Any, env: Any) -> None:
    outcome, _, _ = await answer("Write it down", note("one"), Message(role="assistant", content="Done."))
    assert (outcome.status, outcome.answer, outcome.steps, outcome.tool_calls) == ("answered", "Done.", 2, 1)
    outcome, history, adapter = await answer("And another", note("two", "c2"), Message(role="assistant", content="Both are there."))
    assert outcome.status == "answered" and [message.role for message in history] == ["user", "assistant", "tool", "assistant"] * 2
    assert [message.content for message in adapter.seen[0] if message.role == "user"] == ["Write it down", "And another"]
    assert adapter.seen[0][0].role == "system" and adapter.seen[0][0].content == adapter.seen[1][0].content
    assert env.is_active and env.diff().summary.tables["notes"].inserted == 2


async def test_limits_count_for_one_answer_and_leave_no_call_open(answer: Any) -> None:
    two = Message(role="assistant", tool_calls=[ToolCall(id=f"c{n}", name="create_note", arguments={"title": str(n)}) for n in (1, 2)])
    outcome, history, _ = await answer("Write two", two, max_tool_calls=1)
    assert (outcome.status, outcome.reason, outcome.tool_calls) == ("limit", "max_tool_calls", 1)
    assert open_calls(history) == []
    refused = json.loads(history[-1].content or "")
    assert history[-1].tool_call_id == "c2" and refused["error"]["code"] == NOT_EXECUTED
    # The next message starts counting again.
    outcome, _, _ = await answer("Go on", note("2", "c3"), Message(role="assistant", content="Now both."), max_tool_calls=1)
    assert (outcome.status, outcome.tool_calls) == ("answered", 1)


async def test_stopping_and_failing_keep_a_history_every_provider_accepts(answer: Any) -> None:
    outcome, history, _ = await answer("Write", note("one"), control=StopAfter(1))
    assert outcome.status == "stopped" and open_calls(history) == []
    outcome, history, _ = await answer("Again", FatalModelError("the key sk-123456 was refused"))
    assert outcome.status == "error" and outcome.error["kind"] == "model_error" and "was refused" in outcome.error["message"]
    assert open_calls(history) == []


async def test_an_empty_reply_is_an_answer_but_not_part_of_the_history(answer: Any) -> None:
    outcome, history, _ = await answer("Hello?", Message(role="assistant", content="  "))
    assert outcome.status == "answered" and [message.role for message in history] == ["user"]


def test_open_calls_looks_at_the_last_reply_only() -> None:
    first, second = note("a", "c1"), note("b", "c2")
    done = Message(role="tool", tool_call_id="c1", name="create_note", content="{}")
    assert open_calls([first, done, second]) == second.tool_calls
    assert open_calls([first, done]) == [] == open_calls([]) == open_calls([first, Message(role="user", content="next")])
    assert open_calls([second, not_executed(second.tool_calls[0])]) == []
