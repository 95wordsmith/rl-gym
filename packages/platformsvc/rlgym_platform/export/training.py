"""Training export (spec §4.7): one finished run per JSONL line, rebuilt from the persisted trajectory.

Only what the model observably produced is exported: visible text, tool calls and tool results. A
provider-supplied reasoning summary is kept (clearly named) in the native format only.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from rlgym_agent.engine import NO_TOOL_CALL_REMINDER
from rlgym_core.export import ExportFormat, ExportMetadata, ExportRewards, TrainingExportRecord
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import Invalid
from ..models import Run, RunEvent
from ..run_mgmt.service import TERMINAL, apply_filters

FORMATS: tuple[str, ...] = ("native", "openai", "anthropic")
_PAGE = 50


# --------------------------------------------------------------------------- conversation
def build_conversation(config: dict[str, Any], events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The conversation as the agent loop conducted it, in a provider-neutral form.

    ``{"role": "assistant", "content": str, "tool_calls": [{"id", "name", "arguments"}]}`` and
    ``{"role": "tool", "tool_call_id", "name", "content"}``; system and user messages carry plain text.
    """
    stop_on_completion = bool((config.get("task") or {}).get("stop_on_completion", True))
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": config.get("system_message_assembled") or ""},
        {"role": "user", "content": config.get("user_prompt") or (config.get("task") or {}).get("user_prompt") or ""},
    ]
    reminder_due = False
    for event in events:
        kind = event.get("type")
        if kind == "agent_message":
            if reminder_due:
                # The loop nudged the model after a turn without a tool call (stop_on_completion = false).
                messages.append({"role": "user", "content": NO_TOOL_CALL_REMINDER})
            calls = [
                {"id": call.get("id"), "name": call.get("name"), "arguments": call.get("arguments") or {}}
                for call in (event.get("data") or {}).get("tool_calls") or []
            ]
            message: dict[str, Any] = {"role": "assistant", "content": event.get("content") or "", "tool_calls": calls}
            if event.get("reasoning_summary"):
                message["reasoning_summary"] = event["reasoning_summary"]
            messages.append(message)
            reminder_due = not calls and not stop_on_completion
        elif kind == "error" and event.get("status") == "parse_error":
            messages.append({"role": "user", "content": json.dumps(event.get("result") or {})})
            reminder_due = False
        elif kind == "tool_result":
            messages.append(
                {"role": "tool", "tool_call_id": event.get("tool_call_id"), "name": event.get("tool_name"), "content": event.get("content") or ""}
            )
    return messages


def to_native(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for message in messages:
        if message["role"] == "assistant":
            item: dict[str, Any] = {"role": "assistant", "content": message["content"]}
            if message["tool_calls"]:
                item["tool_calls"] = message["tool_calls"]
            if message.get("reasoning_summary"):
                item["reasoning_summary"] = message["reasoning_summary"]
            out.append(item)
        elif message["role"] == "tool":
            out.append({"role": "tool", "tool_call_id": message["tool_call_id"], "name": message["name"], "content": message["content"]})
        else:
            out.append({"role": message["role"], "content": message["content"]})
    return out


def to_openai(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """OpenAI chat-completions messages (function tool calls with JSON-string arguments)."""
    out = []
    for message in messages:
        if message["role"] == "assistant":
            item: dict[str, Any] = {"role": "assistant", "content": message["content"] or None}
            if message["tool_calls"]:
                item["tool_calls"] = [
                    {"id": call["id"], "type": "function", "function": {"name": call["name"], "arguments": json.dumps(call["arguments"])}}
                    for call in message["tool_calls"]
                ]
            elif item["content"] is None:
                item["content"] = ""
            out.append(item)
        elif message["role"] == "tool":
            out.append({"role": "tool", "tool_call_id": message["tool_call_id"], "content": message["content"]})
        else:
            out.append({"role": message["role"], "content": message["content"]})
    return out


def to_anthropic(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Anthropic Messages format: top-level system prompt, ``tool_use`` / ``tool_result`` content blocks,
    strictly alternating user / assistant turns (consecutive user-side items are merged)."""
    system = ""
    out: list[dict[str, Any]] = []

    def user_blocks() -> list[dict[str, Any]]:
        if not out or out[-1]["role"] != "user":
            out.append({"role": "user", "content": []})
        return out[-1]["content"]

    for message in messages:
        role = message["role"]
        if role == "system":
            system = message["content"]
        elif role == "user":
            user_blocks().append({"type": "text", "text": message["content"]})
        elif role == "tool":
            user_blocks().append({"type": "tool_result", "tool_use_id": message["tool_call_id"], "content": message["content"]})
        else:
            blocks: list[dict[str, Any]] = []
            if message["content"]:
                blocks.append({"type": "text", "text": message["content"]})
            blocks.extend({"type": "tool_use", "id": call["id"], "name": call["name"], "input": call["arguments"]} for call in message["tool_calls"])
            if not blocks:
                blocks.append({"type": "text", "text": ""})
            out.append({"role": "assistant", "content": blocks})
    return system, out


def convert_tools(tools: list[dict[str, Any]], fmt: str) -> list[dict[str, Any]]:
    if fmt == "openai":
        return [
            {"type": "function", "function": {"name": tool["name"], "description": tool.get("description", ""), "parameters": tool.get("input_schema", {})}}
            for tool in tools
        ]
    return [{"name": tool["name"], "description": tool.get("description", ""), "input_schema": tool.get("input_schema", {})} for tool in tools]


# --------------------------------------------------------------------------- records
def training_record(run: Run, events: list[dict[str, Any]], fmt: str = "native") -> TrainingExportRecord:
    if fmt not in FORMATS:
        raise Invalid(f"format must be one of {', '.join(FORMATS)}", details={"field": "format"})
    config = dict(run.config_snapshot or {})
    outcome = dict(run.outcome or {})
    conversation = build_conversation(config, events)
    system: str | None = None
    if fmt == "openai":
        messages = to_openai(conversation)
    elif fmt == "anthropic":
        system, messages = to_anthropic(conversation)
    else:
        messages = to_native(conversation)
    model = config.get("model") or {}
    typed_format: ExportFormat = fmt  # type: ignore[assignment]
    return TrainingExportRecord(
        run_id=run.id,
        task_id=run.task_id,
        gym=f"{run.gym_id}@{run.gym_version}",
        model=run.model_label,
        system=system,
        messages=messages,
        tools=convert_tools(config.get("tools_exposed") or [], fmt),
        rewards=ExportRewards(
            terminal=run.terminal_reward, shaped=run.shaped_reward, success=run.success, per_step=list(outcome.get("per_step_shaping") or [])
        ),
        verifier_results=list(outcome.get("verifier_results") or []),
        metadata=ExportMetadata(
            seed=run.seed,
            difficulty=run.difficulty,
            category=run.category,
            termination=run.termination_reason,
            benchmark=run.benchmark,
            is_scripted=run.is_scripted,
            format=typed_format,
            task_name=run.task_name,
            status=run.status,
            tool_mode=model.get("effective_tool_mode") or model.get("tool_mode"),
            resolved_model_version=model.get("resolved_version"),
            steps=run.steps,
            tool_calls=run.tool_calls,
            tokens_in=run.tokens_in,
            tokens_out=run.tokens_out,
            estimated_cost=run.estimated_cost,
            duration_ms=run.duration_ms,
            batch_id=run.batch_id,
            repeat_index=run.repeat_index,
            gym_manifest_hash=(config.get("gym") or {}).get("manifest_hash"),
            initial_state_hash=run.initial_state_hash,
            final_state_hash=run.final_state_hash,
        ),
    )


async def run_events(session: AsyncSession, run_id: str) -> list[dict[str, Any]]:
    statement = select(RunEvent.payload).where(RunEvent.run_id == run_id).order_by(RunEvent.seq)
    return [dict(payload) for payload in (await session.scalars(statement)).all()]


def export_statement(
    *,
    success_only: bool = False,
    min_reward: float | None = None,
    evaluated_only: bool = True,
    include_scripted: bool = False,
    model_id: str | None = None,
    gym_id: str | None = None,
    task_id: str | None = None,
    benchmark: str | None = None,
    batch_id: str | None = None,
    run_ids: list[str] | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> Any:
    """Finished runs matching the export filters (spec §4.7), oldest first.

    Scripted (testing-only) runs are left out unless explicitly requested; when included they are flagged
    in ``metadata.is_scripted``. Cancelled runs are never exported.
    """
    statement = apply_filters(
        select(Run),
        model_id=model_id,
        gym_id=gym_id,
        task_id=task_id,
        benchmark=benchmark,
        batch_id=batch_id,
        run_ids=run_ids,
        since=since,
        until=until,
        scripted="include" if include_scripted else "exclude",
    ).where(Run.status.in_(tuple(TERMINAL - {"cancelled"})))
    if success_only:
        statement = statement.where(Run.success.is_(True))
    if evaluated_only or min_reward is not None:
        statement = statement.where(Run.terminal_reward.is_not(None))
    if min_reward is not None:
        statement = statement.where(Run.terminal_reward >= min_reward)
    return statement.order_by(Run.id)


async def iter_jsonl(platform: PlatformContext, *, fmt: str = "native", limit: int | None = None, **filters: Any) -> AsyncIterator[str]:
    """Yield one JSON line per run, reading runs in small pages so that memory use stays flat."""
    if fmt not in FORMATS:
        raise Invalid(f"format must be one of {', '.join(FORMATS)}", details={"field": "format"})
    statement = export_statement(**filters)
    last_id = ""
    emitted = 0
    while True:
        async with platform.sessions() as session:
            runs = list((await session.scalars(statement.where(Run.id > last_id).limit(_PAGE))).all())
            if not runs:
                return
            for run in runs:
                record = training_record(run, await run_events(session, run.id), fmt)
                yield record.model_dump_json(exclude_none=True) + "\n"
                emitted += 1
                if limit is not None and emitted >= limit:
                    return
            last_id = runs[-1].id


async def count(session: AsyncSession, **filters: Any) -> int:
    from sqlalchemy import func

    statement = export_statement(**filters)
    return int(await session.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0)
