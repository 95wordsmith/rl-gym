"""Running the tool calls of a hand-written conversation on its database copy.

The state of the copy is a function of the calls made so far, in order. So after an edit there are two cases:
the calls that already ran are still the beginning of the new list (only the new ones run), or they are not
(the copy goes back to its start and every call runs again). Either way the result turns are written here,
from what the environment returned, and nowhere else.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from rlgym_core import SftToolCall, SftToolResult, SftTurn, ToolCallAction, to_iso
from rlgym_envruntime import Environment, EpisodeStateError

from ..db import new_id
from ..errors import Invalid

ERROR_RECOVERY = "error_recovery"
MAX_TOOL_CALLS = 200
MAX_TURNS = 400


def new_turn_id() -> str:
    return f"t_{new_id().lower()}"


def new_call_id() -> str:
    return f"call_{new_id().lower()}"


def signature(call: SftToolCall) -> str:
    """Two calls with the same signature do the same thing to the same state."""
    return json.dumps([call.name, call.arguments], sort_keys=True, ensure_ascii=False, default=str)


def authored(turns: list[SftTurn]) -> list[SftTurn]:
    """The turns a person wrote, without the results the platform added."""
    return [turn for turn in turns if turn.role != "tool"]


def results_by_call(turns: list[SftTurn]) -> dict[str, SftTurn]:
    return {turn.tool_call_id: turn for turn in turns if turn.role == "tool" and turn.tool_call_id}


def executed(turns: list[SftTurn]) -> list[tuple[str, str]]:
    """``(call id, signature)`` of every call that has a result, in the order they ran."""
    calls = {call.id: call for turn in turns for call in turn.tool_calls}
    return [(turn.tool_call_id, signature(calls[turn.tool_call_id])) for turn in turns if turn.role == "tool" and turn.tool_call_id in calls]


def facts(env: Environment) -> dict[str, Any]:
    status = env.status
    return {
        "gym_name": env.package.manifest.name,
        "package_hash": env.package.package_hash,
        "principal": env.describe()["principal"],
        "start_time": to_iso(status.initial_time),
        "initial_state_hash": status.initial_snapshot_hash,
    }


def run_call(env: Environment, call: SftToolCall) -> SftToolResult:
    """Make one call and return what a model would get back."""
    outcome = env.step(ToolCallAction(tool_name=call.name, arguments=call.arguments, call_id=call.id), summarize=False)
    if outcome.terminated or outcome.truncated:
        raise Invalid("The environment ended the episode: this conversation has more tool calls than a database copy allows.")
    return SftToolResult(ok=outcome.info.tool_status == "ok", content=outcome.observation.text, error_code=outcome.info.error_code)


def _same(left: SftToolResult | None, right: SftToolResult) -> bool:
    return left is not None and left.ok == right.ok and left.content == right.content


def _result_turn(call: SftToolCall, result: SftToolResult, before: SftTurn | None) -> SftTurn:
    """The turn for a call that just ran. ``before`` is the turn the same call had, if it ran earlier."""
    if before is None or before.result is None:
        return SftTurn(id=new_turn_id(), role="tool", tool_call_id=call.id, tool_name=call.name, result=result)
    turn = before.model_copy(update={"tool_name": call.name, "result": result})
    if _same(before.result, result):
        pass  # what the author saw is still what happens
    elif before.changed_by_replay and _same(before.previous_result, result):
        turn.changed_by_replay, turn.previous_result = False, None  # it changed back before anybody confirmed the change
    else:
        turn.changed_by_replay = True
        turn.previous_result = before.previous_result if before.changed_by_replay else before.result
    if result.ok and turn.kept_error:
        turn.kept_error = False
        turn.tags = [tag for tag in turn.tags if tag != ERROR_RECOVERY]
    return turn


def synchronise(
    env: Environment,
    wanted: list[SftTurn],
    known: dict[str, SftTurn],
    ran: list[tuple[str, str]],
    restart: Callable[[Environment], None],
    *,
    from_start: bool = False,
) -> tuple[list[SftTurn], dict[str, Any]]:
    """Bring the copy and the result turns in line with the turns the author wrote.

    ``wanted`` holds user and assistant turns only; ``known`` the result turns of before, by call;
    ``ran`` the calls the copy has executed. Returns the whole conversation and the facts of the copy.
    """
    calls = [call for turn in wanted for call in turn.tool_calls]
    if len(calls) > MAX_TOOL_CALLS:
        raise Invalid(f"A trajectory can hold at most {MAX_TOOL_CALLS} tool calls.")
    if len(wanted) + len(calls) > MAX_TURNS:
        raise Invalid(f"A trajectory can hold at most {MAX_TURNS} turns.")
    ids = [call.id for call in calls]
    if len(set(ids)) != len(ids):
        raise Invalid("Two tool calls have the same id.")

    keep = 0
    if not from_start:
        try:
            in_step = env.status.status == "active" and env.status.tool_calls == len(ran)
        except EpisodeStateError:
            in_step = False
        if in_step and len(calls) >= len(ran) and all(
            calls[index].id == call_id and signature(calls[index]) == done and call_id in known for index, (call_id, done) in enumerate(ran)
        ):
            keep = len(ran)
        else:
            from_start = True
    if from_start:
        restart(env)
        keep = 0

    answered: dict[str, SftTurn] = {}
    for index, call in enumerate(calls):
        answered[call.id] = known[call.id] if index < keep else _result_turn(call, run_call(env, call), known.get(call.id))

    conversation: list[SftTurn] = []
    for turn in wanted:
        conversation.append(turn)
        conversation.extend(answered[call.id] for call in turn.tool_calls)
    return conversation, facts(env)
