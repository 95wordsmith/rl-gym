"""End to end: the real agent loop drives the Helpdesk gym through the ReAct fallback.

The "model" is a fake chat adapter that can only produce text (no tool calling); everything else
is real: ``EpisodeRunner``, the gym's tools and database, the task's verifiers.
"""

from __future__ import annotations

import asyncio
import json

from providers_support import model_config
from rlgym_agent import EpisodeRunner, MemorySink
from rlgym_core import (
    Capabilities,
    ConnectionStatus,
    Message,
    ModelResponse,
    SamplingParams,
    StepType,
    TaskDefinition,
    TerminationReason,
    Usage,
)
from rlgym_core.tools import ToolSpec
from rlgym_envruntime import EnvManager, GymRegistry
from rlgym_evaluation import make_task_evaluator
from rlgym_providers import ReActAdapter

TASK_NAME = "Raise the priority of an outage ticket"

READ_TICKET = 'Thought: I should look at the ticket first.\nAction: get_ticket\nAction Input: {"ticket_id": "T-1107"}'
PROSE = "The ticket is about a checkout outage, so I will now raise its priority to urgent."
RAISE_PRIORITY = 'Action: set_ticket_priority\nAction Input:\n```json\n{"ticket_id": "T-1107", "priority": "urgent"}\n```'
FINAL = "Thought: The change is done.\nFinal Answer: I raised ticket T-1107 to urgent priority."


class TextOnlyChatModel:
    """A chat model without tool calling: answers with the next queued text and records what it was sent."""

    def __init__(self, replies: list[str]) -> None:
        self.config = model_config("openai_compatible", "text-only", tool_mode="react")
        self.replies = list(replies)
        self.seen: list[list[tuple[str, str | None]]] = []
        self.tools_seen: list[list[ToolSpec]] = []
        self.params_seen: list[SamplingParams] = []

    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        self.seen.append([(message.role, message.content) for message in messages])
        self.tools_seen.append(list(tools))
        self.params_seen.append(params)
        text = self.replies.pop(0)
        return ModelResponse(
            message=Message(role="assistant", content=text),
            finish_reason="stop",
            usage=Usage(tokens_in=100, tokens_out=20),
            resolved_model="text-only",
            latency_ms=1.0,
        )

    def capabilities(self) -> Capabilities:
        return Capabilities(native_tool_calling=False, parallel_tool_calls=False)

    async def test_connection(self) -> ConnectionStatus:
        return ConnectionStatus(ok=True, message="fake")

    async def aclose(self) -> None:
        return None


def helpdesk_task(registry: GymRegistry) -> TaskDefinition:
    return next(task for task in registry.get("helpdesk").oracle_tasks() if task.name == TASK_NAME)


async def run_episode(task: TaskDefinition, manager: EnvManager, inner: TextOnlyChatModel):
    adapter = ReActAdapter(inner)
    evaluator = make_task_evaluator(task, python_runner=None)
    env = await asyncio.to_thread(manager.create, task.gym.id, task.gym.version, kind="test", evaluator=evaluator)
    sink = MemorySink()
    try:
        runner = EpisodeRunner(env=env, adapter=adapter, task=task, model=inner.config, sink=sink)
        outcome = await runner.run()
        return outcome, sink.steps, runner.evaluation_report
    finally:
        try:
            await asyncio.to_thread(env.close)
        finally:
            if env.instance_id:
                await asyncio.to_thread(manager.delete, env.instance_id)


async def test_react_episode_solves_a_helpdesk_task(registry: GymRegistry, manager: EnvManager) -> None:
    task = helpdesk_task(registry)
    inner = TextOnlyChatModel([READ_TICKET, PROSE, RAISE_PRIORITY, FINAL])
    outcome, steps, evaluation = await run_episode(task, manager, inner)

    # The task's own verifiers (priority, audit event, no collateral damage) pass.
    assert outcome.termination_reason == TerminationReason.final_answer
    assert outcome.success is True, evaluation
    assert outcome.final_answer == "I raised ticket T-1107 to urgent priority."
    assert (outcome.tool_calls, outcome.parse_errors) == (2, 1)
    assert (outcome.tokens_in, outcome.tokens_out) == (400, 80)
    assert inner.replies == []

    # The model never received native tool definitions: only text.
    assert inner.tools_seen == [[], [], [], []]
    first = inner.seen[0]
    assert [role for role, _ in first] == ["system", "user"]
    system_text = first[0][1] or ""
    assert system_text.startswith(task.system_message or "")
    assert "# Tool protocol" in system_text and "### set_ticket_priority" in system_text and "### get_ticket" in system_text
    assert "Final Answer:" in system_text
    # The system prompt is identical on every turn.
    assert all(seen[0] == first[0] for seen in inner.seen)

    last = inner.seen[-1]
    assert [role for role, _ in last] == ["system", "user", "assistant", "user", "assistant", "user", "assistant", "user"]
    assert last[2] == ("assistant", READ_TICKET)
    observation = last[3][1] or ""
    assert observation.startswith("Observation: ")
    ticket = json.loads(observation.removeprefix("Observation: "))
    assert ticket["ok"] is True and "T-1107" in observation
    # The protocol violation came back as the engine's PARSE_ERROR message, which the model can read.
    assert last[4] == ("assistant", PROSE)
    parse_error = json.loads(last[5][1] or "")
    assert parse_error["ok"] is False and parse_error["error"]["code"] == "PARSE_ERROR"
    assert "does not follow the tool protocol" in parse_error["error"]["message"]
    assert last[6] == ("assistant", RAISE_PRIORITY)
    update = json.loads((last[7][1] or "").removeprefix("Observation: "))
    assert update["ok"] is True

    # The trajectory shows the model's text as written, real tool calls and one parse error.
    calls = [(step.tool_name, step.arguments, step.tool_call_id) for step in steps if step.type == StepType.tool_call]
    assert calls == [
        ("get_ticket", {"ticket_id": "T-1107"}, "call_1_0"),
        ("set_ticket_priority", {"ticket_id": "T-1107", "priority": "urgent"}, "call_3_0"),
    ]
    agent_texts = [step.content for step in steps if step.type == StepType.agent_message]
    assert agent_texts == [READ_TICKET, PROSE, RAISE_PRIORITY, "I raised ticket T-1107 to urgent priority."]
    assert all(step.reasoning_summary is None for step in steps)
    errors = [step for step in steps if step.type == StepType.error]
    assert len(errors) == 1 and errors[0].status == "parse_error"


async def test_react_episode_reports_unknown_tools_and_bad_json_then_recovers(registry: GymRegistry, manager: EnvManager) -> None:
    task = helpdesk_task(registry)
    replies = [
        'Action: escalate_ticket\nAction Input: {"ticket_id": "T-1107"}',
        "Action: set_ticket_priority\nAction Input: {ticket_id: T-1107, priority: urgent}",
        'Action: set_ticket_priority\nAction Input: {"ticket_id": "T-1107", "priority": "urgent"}\nFinal Answer: done',
        'Action: set_ticket_priority\nAction Input: {"ticket_id": "T-1107", "priority": "urgent"}',
        "Final Answer: Priority of T-1107 is now urgent.",
    ]
    inner = TextOnlyChatModel(replies)
    outcome, steps, evaluation = await run_episode(task, manager, inner)

    assert outcome.success is True, evaluation
    assert (outcome.tool_calls, outcome.parse_errors) == (1, 3)
    messages = [step.content or "" for step in steps if step.type == StepType.error]
    assert "Unknown tool 'escalate_ticket'" in messages[0]
    assert "not valid JSON" in messages[1]
    assert "both an Action and a Final Answer" in messages[2]
    # Nothing was executed for the rejected replies: the only tool call is the valid one (turn 4).
    assert [step.tool_call_id for step in steps if step.type == StepType.tool_call] == ["call_4_0"]


async def test_react_episode_without_any_action_fails_the_task(registry: GymRegistry, manager: EnvManager) -> None:
    task = helpdesk_task(registry)
    inner = TextOnlyChatModel(["Final Answer: I raised the priority."])
    outcome, steps, _ = await run_episode(task, manager, inner)

    assert outcome.termination_reason == TerminationReason.final_answer
    assert outcome.final_answer == "I raised the priority."
    # Claiming success without calling a tool changes nothing, and the verifiers say so.
    assert outcome.success is False and outcome.tool_calls == 0
    assert not [step for step in steps if step.type == StepType.tool_call]
