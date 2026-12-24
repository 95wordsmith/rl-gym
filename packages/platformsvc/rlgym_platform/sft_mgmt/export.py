"""One trajectory as a line of training data (D-78, D-79): OpenAI-style messages, or ShareGPT.

A line holds what a model would have seen and what the assistant did: the instructions, the tools, the turns
and the results the platform wrote. It holds nothing of the hidden state. The thinking is written under a key
whose name is a setting, so that it matches the chat template of the model to be trained. A project without
thinking mode has no such key in any line; a thinking project can be exported without it, and the line then
says so. Every line is checked against its JSON Schema before it leaves this module.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from jsonschema import Draft202012Validator
from rlgym_core import (
    SFT_DEFAULT_THINKING_FIELD,
    SFT_EXPORT_FORMATS,
    SFT_EXPORT_SCHEMA_VERSION,
    SftSettings,
    SftTurn,
    sft_export_schema,
    sft_thinking_field_problem,
)

from ..errors import Invalid

SCHEMA_VERSION = SFT_EXPORT_SCHEMA_VERSION
FORMATS = SFT_EXPORT_FORMATS
DEFAULT_THINKING_FIELD = SFT_DEFAULT_THINKING_FIELD


@dataclass
class Source:
    """What a line is built from. Everything in it is something the author sees."""

    id: str
    turns: list[SftTurn]
    thinking_mode: bool
    #: The instructions as a model call carries them, and the tools as ``{name, description, input_schema}``.
    system_message: str
    tools: list[dict[str, Any]]
    gym: str
    seed_database: str
    project_id: str = ""
    task_id: str | None = None
    version: int = 0
    #: ``not_reviewed``, ``peer_reviewed`` or ``self_reviewed``.
    review: str = "not_reviewed"
    #: The safety tags; empty while the trajectory has none.
    safety: dict[str, Any] = field(default_factory=dict)


def text(value: Any) -> str:
    """JSON on one line, the way it is written into a file."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def seed_name(settings: SftSettings) -> str:
    start = settings.initial_state
    if start.type == "seed_database":
        return start.seed_id or "default"
    reference = start.snapshot_id or start.database_id or start.run_id
    return f"{start.type}:{reference}" if reference else start.type


def authorship(turns: list[SftTurn]) -> str:
    """``human`` only when every text and every thinking was written by a person."""
    by_model = any(turn.origin != "human" or turn.thinking_origin not in (None, "human") for turn in turns if turn.role != "tool")
    return "model_assisted" if by_model else "human"


def check_format(fmt: str, thinking_field: str) -> None:
    problem = sft_thinking_field_problem(fmt, thinking_field)
    if problem:
        raise Invalid(problem, details={"code": "EXPORT_SETTING"})


def _call_ids(turns: list[SftTurn]) -> dict[str, str]:
    """Short ids in the order of the calls: the same conversation gives the same line, whenever it was written."""
    ids: dict[str, str] = {}
    for turn in turns:
        for call in turn.tool_calls:
            ids[call.id] = f"call_{len(ids) + 1}"
    return ids


call_ids = _call_ids


def _results(turns: list[SftTurn]) -> dict[str, SftTurn]:
    return {turn.tool_call_id: turn for turn in turns if turn.role == "tool" and turn.tool_call_id}


def _metadata(source: Source, with_thinking: bool) -> dict[str, Any]:
    metadata: dict[str, Any] = {"thinking_mode": source.thinking_mode}
    if source.thinking_mode and not with_thinking:
        metadata["thinking_stripped"] = True
    safety = source.safety or {}
    metadata.update(
        gym=source.gym,
        seed_database=source.seed_database,
        authorship=authorship(source.turns),
        review=source.review,
        safety=(
            {
                "safety_relevant": bool(safety.get("safety_relevant")),
                "risk_types": list(safety.get("risk_types") or []),
                "expected_behavior": str(safety.get("expected_behavior") or "proceed"),
                "severity": safety.get("severity"),
            }
            if "safety_relevant" in safety
            else None
        ),
        project=source.project_id,
        task=source.task_id,
        version=source.version,
    )
    return metadata


def _openai(source: Source, key: str | None) -> dict[str, Any]:
    ids, results = _call_ids(source.turns), _results(source.turns)
    messages: list[dict[str, Any]] = [{"role": "system", "content": source.system_message}]
    for turn in source.turns:
        if turn.role == "user":
            messages.append({"role": "user", "content": turn.content})
        elif turn.role == "assistant":
            message: dict[str, Any] = {"role": "assistant"}
            if key:
                message[key] = turn.thinking or ""
            message["content"] = turn.content
            if turn.tool_calls:
                message["tool_calls"] = [
                    {"id": ids[call.id], "type": "function", "function": {"name": call.name, "arguments": text(call.arguments)}} for call in turn.tool_calls
                ]
            messages.append(message)
            for call in turn.tool_calls:
                answer = results.get(call.id)
                if answer is not None and answer.result is not None:
                    messages.append({"role": "tool", "tool_call_id": ids[call.id], "content": answer.result.content})
    tools = [{"type": "function", "function": {"name": tool["name"], "description": tool.get("description", ""), "parameters": tool["input_schema"]}} for tool in source.tools]
    return {"id": f"sft_{source.id.lower()}", "messages": messages, "tools": tools}


def _as_data(content: str) -> Any:
    try:
        return json.loads(content)
    except ValueError:
        return content


def _sharegpt(source: Source, key: str | None) -> dict[str, Any]:
    results = _results(source.turns)
    conversations: list[dict[str, Any]] = []
    for turn in source.turns:
        if turn.role == "user":
            conversations.append({"from": "human", "value": turn.content})
        elif turn.role == "assistant" and not turn.tool_calls:
            message: dict[str, Any] = {"from": "gpt", "value": turn.content}
            if key:
                message[key] = turn.thinking or ""
            conversations.append(message)
        elif turn.role == "assistant":
            calls = [{"name": call.name, "arguments": call.arguments} for call in turn.tool_calls]
            message = {"from": "function_call", "value": text(calls[0] if len(calls) == 1 else calls)}
            if turn.content.strip():
                message["content"] = turn.content
            if key:
                message[key] = turn.thinking or ""
            conversations.append(message)
            answers = [results[call.id].result.content for call in turn.tool_calls if call.id in results and results[call.id].result is not None]  # type: ignore[union-attr]
            if answers:
                conversations.append({"from": "observation", "value": answers[0] if len(calls) == 1 else text([_as_data(answer) for answer in answers])})
    tools = [{"name": tool["name"], "description": tool.get("description", ""), "parameters": tool["input_schema"]} for tool in source.tools]
    return {"id": f"sft_{source.id.lower()}", "conversations": conversations, "system": source.system_message, "tools": text(tools)}


def build(source: Source, fmt: str = "openai", *, thinking_field: str = DEFAULT_THINKING_FIELD, strip_thinking: bool = False) -> dict[str, Any]:
    """The line of one trajectory. Without thinking mode there is no thinking to write, whatever is asked."""
    check_format(fmt, thinking_field)
    with_thinking = source.thinking_mode and not strip_thinking
    key = thinking_field if with_thinking else None
    line = _openai(source, key) if fmt == "openai" else _sharegpt(source, key)
    line["metadata"] = _metadata(source, with_thinking)
    return line


def problems(line: dict[str, Any], fmt: str, thinking_field: str = DEFAULT_THINKING_FIELD) -> list[str]:
    """What is wrong with a line: against its JSON Schema, and what a schema cannot say."""
    check_format(fmt, thinking_field)
    validator = Draft202012Validator(sft_export_schema(fmt, thinking_field))
    found = sorted(validator.iter_errors(line), key=lambda error: [str(part) for part in error.absolute_path])
    out = [f"/{'/'.join(str(part) for part in error.absolute_path)}: {error.message[:300]}" for error in found[:20]]
    if out:
        return out
    if fmt == "openai":
        open_calls: list[str] = []
        for index, message in enumerate(line["messages"]):
            if message["role"] == "assistant":
                if open_calls:
                    out.append(f"/messages/{index}: the calls {', '.join(open_calls)} have no result before the next assistant message.")
                open_calls = [call["id"] for call in message.get("tool_calls", [])]
                for number, call in enumerate(message.get("tool_calls", [])):
                    try:
                        arguments = json.loads(call["function"]["arguments"])
                    except ValueError:
                        arguments = None
                    if not isinstance(arguments, dict):
                        out.append(f"/messages/{index}/tool_calls/{number}: the arguments are not a JSON object.")
            elif message["role"] == "tool":
                if message["tool_call_id"] not in open_calls:
                    out.append(f"/messages/{index}: a result without the call it answers.")
                else:
                    open_calls.remove(message["tool_call_id"])
        if open_calls:
            out.append(f"/messages: the calls {', '.join(open_calls)} have no result.")
    else:
        for index, message in enumerate(line["conversations"]):
            if message["from"] == "function_call":
                try:
                    calls = json.loads(message["value"])
                except ValueError:
                    calls = None
                calls = [calls] if isinstance(calls, dict) else calls
                if not isinstance(calls, list) or not calls or not all(isinstance(call, dict) and isinstance(call.get("name"), str) and isinstance(call.get("arguments"), dict) for call in calls):
                    out.append(f"/conversations/{index}: the value is not a call {{name, arguments}} or a list of calls.")
                following = line["conversations"][index + 1] if index + 1 < len(line["conversations"]) else None
                if following is None or following["from"] != "observation":
                    out.append(f"/conversations/{index}: a call without the result after it.")
            elif message["from"] == "observation" and (index == 0 or line["conversations"][index - 1]["from"] != "function_call"):
                out.append(f"/conversations/{index}: a result without the call before it.")
        try:
            json.loads(line["tools"])
        except ValueError:
            out.append("/tools: not JSON text.")
    return out


def checked(source: Source, fmt: str = "openai", *, thinking_field: str = DEFAULT_THINKING_FIELD, strip_thinking: bool = False) -> dict[str, Any]:
    """Build a line and refuse to hand it out when it does not pass its schema."""
    line = build(source, fmt, thinking_field=thinking_field, strip_thinking=strip_thinking)
    found = problems(line, fmt, thinking_field)
    if found:
        raise Invalid("This trajectory cannot be exported: " + "; ".join(found[:5]), details={"code": "EXPORT_INVALID", "errors": found})
    return line


def content_hash(source: Source) -> str:
    """The same conversation in the same environment has the same hash, whoever wrote it and whenever."""
    line = build(source, "openai", thinking_field=DEFAULT_THINKING_FIELD)
    body = {"messages": line["messages"], "tools": [tool["function"]["name"] for tool in line["tools"]], "gym": source.gym, "seed_database": source.seed_database}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
