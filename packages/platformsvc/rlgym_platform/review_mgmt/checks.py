"""The part of a review that needs no opinion: checks with a definite answer (D-70).

Some repeat the validation. The others answer what a validation does not ask: does every verifier tell a solved
task from an unsolved one, would anybody notice a step that was left out, can the agent know the values it needs,
and what did the runs so far show.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field
from rlgym_agent import validate_task
from rlgym_core import StateDiff, TaskDefinition, ToolCallAction
from rlgym_core.verifiers import iter_verifiers
from rlgym_envruntime import SUBMIT_TOOL_SPEC, Environment, GymPackage, open_sqlite
from rlgym_providers import FatalModelError, resolve_references
from rlgym_sdk import placeholders, quote_ident
from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..models import Run, Task
from ..task_mgmt import service as tasks
from ..task_mgmt import workbench
from ..task_mgmt.validation import validation_slots

#: At most this many steps are left out one by one: each needs the solution to be replayed.
MAX_LEFT_OUT = 10
#: Finished runs that are looked at, newest first.
MAX_RUNS = 200
FINISHED = ("succeeded", "failed", "timed_out")
LIMIT_REASONS = ("max_steps", "max_tool_calls", "timeout", "token_limit")


class Check(BaseModel):
    id: str
    group: Literal["solution", "verifiers", "request", "runs"]
    label: str
    #: ``info`` reports something without judging it; ``skip`` means that the check could not be carried out.
    status: Literal["pass", "warn", "fail", "skip", "info"]
    detail: str
    #: What the author can do about it.
    advice: str = ""
    data: dict[str, Any] = Field(default_factory=dict)


@dataclass
class Evidence:
    """What came to light along the way. The reviewing model sees it too."""

    #: The golden solution step by step, with the arguments and results of this replay.
    steps: list[dict[str, Any]] = field(default_factory=list)
    changes: StateDiff | None = None
    #: One entry per verifier, as the workbench reports them (``verdict``, ``before``, ``after``).
    verifiers: list[dict[str, Any]] = field(default_factory=list)
    #: The instructions and tools exactly as an agent gets them.
    preview: dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- which version of a task
def identity(definition: TaskDefinition) -> str:
    """A hash that is equal for the same version of a task. The seed is left out: rollouts repeat a task with several."""
    same = definition.model_copy(deep=True)
    same.episode.seed = 0
    return same.definition_hash()


def definition_of_run(run: Run) -> TaskDefinition:
    """The task as it was when the run was started."""
    config = run.config_snapshot
    data = dict(config["task"])
    if config.get("initial_state_ref"):
        data["initial_state"] = config["initial_state_ref"]
    return TaskDefinition.model_validate(data)


# --------------------------------------------------------------------------- 1. the validation, in plain words
_SANDBOX = "only run inside the sandbox"
#: id → (group, label, advice when it did not pass)
_VALIDATION: dict[str, tuple[Any, str, str]] = {
    "gym": ("solution", "The gym is available", "Register this version of the gym again, or move the task to the present one."),
    "environment": ("solution", "The environment can be started", "Check the starting database, the acting user and the clock."),
    "oracle_present": ("solution", "A golden solution is recorded", "Record it in the task form: run the tools on the working copy and take the calls over."),
    "solvable": ("solution", "The golden solution solves the task", "Open the task form and run the verifiers: they show which one refuses the solution, or which step fails."),
    "deterministic": ("solution", "The result is the same every time", "A tool depends on the real clock, on chance or on an undefined order. This has to be repaired in the gym."),
    "gym_output_schemas": ("solution", "The tools answer as they describe", "A result does not match the tool's own description. Agents rely on that description."),
    "verifiers_present": ("verifiers", "The task has verifiers", "Add a verifier that inspects the database after the work."),
    "not_trivial": ("verifiers", "Doing nothing does not count as solved", "Add a verifier that demands the change itself, not a state that exists from the start."),
    "collateral_check": ("verifiers", "Unwanted changes are noticed", "Add a verifier of the kind “State diff” with the changes that are allowed."),
    "prompt_hygiene": ("request", "The request does not give away what must be looked up", "Describe the record the way a person would, and let the agent find its id."),
}


def _passed(definition: TaskDefinition) -> dict[str, str]:
    """What the passed checks of a validation mean, in plain words. The validator writes for the authors of gyms."""
    return {
        "oracle_present": f"It has {_count(len(definition.oracle_solution or []), 'step')}.",
        "verifiers_present": f"{_count(len([verifier for verifier in definition.verifiers if verifier.type != 'llm_judge']), 'verifier')}, each deciding by facts and not by a model.",
        "solvable": "Carried out in a fresh environment, it earns the full reward.",
        "not_trivial": "An agent that does nothing fails.",
        "deterministic": "Carried out twice, it leaves exactly the same database and gets the same verdict.",
        "collateral_check": "Changes outside the allowed ones make the task fail.",
        "prompt_hygiene": "It contains no value that the golden solution looks up first.",
    }


async def _validation(platform: PlatformContext, session: AsyncSession, definition: TaskDefinition, row: Task | None) -> tuple[list[Check], bool]:
    """The validation's checks; its stored report is used when it was made for exactly this task. → ``(checks, stored)``"""
    report: dict[str, Any] | None = None
    if row is not None:
        status, stale = tasks.effective_validation(platform, row)
        if status in ("validated", "invalid") and not stale and not (row.validation_report or {}).get("pending"):
            report = row.validation_report
    stored = report is not None
    if report is None:
        pinned, package = await tasks.pin_definition(platform, session, definition.model_copy(deep=True))
        pinned.initial_state, _ = await tasks.resolve_initial_state(platform, session, pinned.initial_state, package)
        async with validation_slots(platform):
            report = (await validate_task(pinned, platform.envs, python_runner=platform.python_runner)).model_dump(mode="json")
    checks = []
    passed = _passed(definition)
    for item in report.get("checks") or []:
        group, label, advice = _VALIDATION.get(item["id"], ("solution", item["label"], ""))
        status = "fail" if item["status"] == "error" else item["status"]
        if status == "fail" and _SANDBOX in item["detail"]:
            status = "skip"  # says nothing about the task
        detail = passed.get(item["id"]) if status == "pass" else None
        detail = detail or item["detail"].replace("Oracle", "Golden solution").replace("oracle solution", "golden solution").replace("the oracle", "the golden solution")
        checks.append(Check(id=item["id"], group=group, label=label, status=status, detail=detail, advice=advice if status in ("warn", "fail") else ""))
    return checks, stored


# --------------------------------------------------------------------------- 2. replaying the golden solution
def _run_without(env: Environment, definition: TaskDefinition, skipped: int) -> None:
    """Carry out the solution without one step. Later steps that build on its result are left out as well."""
    results: list[dict[str, Any]] = []
    for index, action in enumerate(definition.oracle_solution or []):
        results.append({})
        if index == skipped or action.tool_name == SUBMIT_TOOL_SPEC.name:
            continue
        try:
            arguments = resolve_references(action.arguments, results)
        except FatalModelError:
            continue
        outcome = env.step(ToolCallAction(tool_name=action.tool_name, arguments=arguments), summarize=False)
        if isinstance(outcome.observation.data, dict):
            results[index] = outcome.observation.data


async def _replay(platform: PlatformContext, session: AsyncSession, definition: TaskDefinition) -> tuple[dict[str, Any], StateDiff, list[dict[str, Any]]]:
    """Solve the task on a scratch copy, then again without each changing step. → ``(solution, changes, left out)``"""
    data = definition.model_dump(mode="json")
    parts = ("oracle_solution", "verifiers", "success_criteria", "reward", "stop_on_completion")
    pinned, package, ref = await workbench.prepare(platform, session, data, parts=parts)
    config = workbench.trial_config(pinned)

    def work(scratch: str) -> dict[str, Any]:
        solution, changes = workbench.solve(platform, scratch, pinned)
        left_out: list[dict[str, Any]] = []
        writers = [index for index, step in enumerate(solution["steps"]) if _changes_state(package, step["tool_name"])]
        for index in writers[:MAX_LEFT_OUT] if solution["completed"] and pinned.verifiers else []:
            env = platform.envs.open(scratch)
            try:
                env.reset(seed=pinned.episode.seed, initial_state=ref, episode_config=config)
                _run_without(env, pinned, index)
            finally:
                env.release()
            report = tasks.dry_run(platform, pinned, package, "", scratch)["report"]
            left_out.append({"index": index, "tool_name": solution["steps"][index]["tool_name"], "accepted": bool(report["success"])})
        return {"solution": solution, "changes": changes, "left_out": left_out, "writers": len(writers)}

    done = await workbench.on_scratch_copy(platform, pinned, package, ref, work)
    done["solution"]["writers"] = done["writers"]
    return done["solution"], done["changes"], done["left_out"]


def _changes_state(package: GymPackage, tool_name: str) -> bool:
    return any(tool.name == tool_name and not tool.read_only for tool in package.registry)


# --------------------------------------------------------------------------- 3. the verifiers
def _each_verifier(entries: list[dict[str, Any]], definition: TaskDefinition) -> Check:
    label = "Every verifier does its job"
    required = {verifier.id: verifier.required for verifier in iter_verifiers(definition.verifiers)}
    listed = [{key: entry[key] for key in ("id", "type", "verdict", "advice")} for entry in entries]
    for item, entry in zip(listed, entries, strict=True):
        error = next((result["error"] for result in (entry["after"], entry["before"]) if result and result.get("error")), None)
        if error:
            item["advice"] = error
            if "VerifierUnavailable" in error:
                item["verdict"] = "unavailable"

    def having(*verdicts: str) -> list[str]:
        return [item["id"] for item in listed if item["verdict"] in verdicts]

    data = {"verifiers": listed}
    broken, rejecting, idle = having("error", "invalid"), having("fails", "inverted"), having("always_passes")
    if not entries:
        return Check(id="each_verifier", group="verifiers", label=label, status="skip", detail="There is no verifier to try.")
    if broken:
        return Check(id="each_verifier", group="verifiers", label=label, status="fail", detail=f"Does not work: {_names(broken)}.", advice="Open the task form and run this verifier: the message says what is wrong.", data=data)
    if any(required.get(name, True) for name in rejecting):
        return Check(id="each_verifier", group="verifiers", label=label, status="fail", detail=f"Rejects the golden solution: {_names(rejecting)}.", advice="Either the verifier or the golden solution is wrong. Compare expected and actual values in the task form.", data=data)
    if having("unavailable"):
        return Check(id="each_verifier", group="verifiers", label=label, status="skip", detail="Python verifiers run only in the sandbox, which is offline. They could not be tried.", data=data)
    if having("solution_failed", "no_solution"):
        return Check(id="each_verifier", group="verifiers", label=label, status="skip", detail="Without a golden solution that works, nobody can tell whether the verifiers recognise a solved task.", data=data)
    if rejecting:
        return Check(id="each_verifier", group="verifiers", label=label, status="warn", detail=f"Optional, but refuses the golden solution: {_names(rejecting)}.", advice="It lowers the reward of good work. Correct it or remove it.", data=data)
    proving, guards = having("works"), [*having("guard"), *idle]
    detail = f"{_count(len(proving), 'verifier')} {'proves' if len(proving) == 1 else 'prove'} the work: not fulfilled before the golden solution, fulfilled after it."
    if guards:
        # They cannot be told from useless ones by trying: that takes an agent that does the unwanted thing.
        detail += f" {_count(len(guards), 'verifier')} {'is' if len(guards) == 1 else 'are'} fulfilled from the start and can only refuse unwanted work: {_names(guards)}."
    return Check(id="each_verifier", group="verifiers", label=label, status="pass", detail=detail, data=data)


def _every_step_counts(solution: dict[str, Any] | None, left_out: list[dict[str, Any]]) -> Check:
    label = "A step that is left out is noticed"
    if solution is None or not solution["steps"] or not solution["completed"]:
        return Check(id="every_step_counts", group="verifiers", label=label, status="skip", detail="This needs a golden solution that works.")
    if not left_out:
        return Check(id="every_step_counts", group="verifiers", label=label, status="info", detail="The golden solution changes nothing, so there is no step to leave out.")
    unnoticed = [item for item in left_out if item["accepted"]]
    more = solution["writers"] - len(left_out)
    if unnoticed:
        steps = ", ".join(f"step {item['index'] + 1} ({item['tool_name']})" for item in unnoticed)
        return Check(
            id="every_step_counts",
            group="verifiers",
            label=label,
            status="warn",
            detail=f"The task counts as solved even without {steps}.",
            advice="If the request asks for this step, add a verifier for it. If not, take the step out of the golden solution.",
            data={"left_out": left_out},
        )
    detail = f"Without any one of the {_count(len(left_out), 'changing step')} the task counts as not solved." if len(left_out) > 1 else "Without its changing step the task counts as not solved."
    return Check(id="every_step_counts", group="verifiers", label=label, status="pass", detail=detail + (f" ({more} more were not tried.)" if more > 0 else ""), data={"left_out": left_out})


def _allowed_changes(definition: TaskDefinition) -> Check | None:
    label = "The allowed changes are narrow"
    guards = definition.collateral_verifiers()
    if not guards:
        return None
    wide = []
    for verifier in guards:
        for change in verifier.allowed_changes or []:
            operations = [op for op in change.ops if op in ("update", "delete")]
            if operations and not change.pk and not change.where:
                wide.append(f"{verifier.id} allows to {' or '.join(operations)} any row of {change.table}")
    if wide:
        return Check(id="allowed_changes", group="verifiers", label=label, status="warn", detail="; ".join(wide) + ".", advice="Name the records (pk) or a condition (where), so that a change to the wrong record is noticed.")
    return Check(id="allowed_changes", group="verifiers", label=label, status="pass", detail="Changes and deletions are allowed for named records only.")


# --------------------------------------------------------------------------- 4. the request
_DATE_OR_TIME = re.compile(r"^\d{4}-\d{2}(-\d{2})?([T ].*)?$|^\d{1,2}:\d{2}(:\d{2})?\s*([ap]m)?$|^\d{1,2}[./]\d{1,2}[./]\d{2,4}$", re.IGNORECASE)
_PLACEHOLDERS = re.compile(
    r"\b(?-i:TODO|TBD|FIXME|XXX+)\b|lorem ipsum|\{\{[^{}]*\}\}|\$\{[^{}]*\}|<(?:your|insert|the|a|an)\b[^<>]{0,40}>|\[(?:your|insert|placeholder|name here|fill in)\b[^\[\]]{0,40}\]",
    re.IGNORECASE,
)


def _leaves(value: Any) -> Iterable[Any]:
    if isinstance(value, dict):
        for item in value.values():
            yield from _leaves(item)
    elif isinstance(value, list):
        for item in value:
            yield from _leaves(item)
    else:
        yield value


def _squash(text: str) -> str:
    """Letters and digits only: "INV 1001" and "inv-1001" are the same."""
    return re.sub(r"[\W_]+", "", text.lower())


def _keys_in(value: Any) -> list[str]:
    """What could be the id or address of a record, also inside a filter or a text ("assignee eq usr_0017")."""
    if not isinstance(value, str) or len(value) > 4_000 or _DATE_OR_TIME.match(value.strip()):
        return []
    parts = re.split(r"[\s,;:=()\[\]{}'\"<>]+", value) if re.search(r"\s", value) else [value.strip()]
    parts = [part.strip(".!?") for part in parts]
    return [part for part in parts if 4 <= len(part) <= 120 and (any(character.isdigit() for character in part) or "@" in part) and not _DATE_OR_TIME.match(part)]


def _records_with(path: Path, values: list[str]) -> dict[str, str]:
    """Which values are the key or the e-mail address of a record in this database → its table."""
    found: dict[str, str] = {}
    handle = open_sqlite(path, read_only=True)
    try:
        inspector = inspect(handle.connection)
        marks, params = placeholders("v", values)
        for table in handle.db.table_names():
            columns = {column["name"] for column in inspector.get_columns(table) if "email" in column["name"].lower()}
            keys = [inspector.get_pk_constraint(table).get("constrained_columns") or []]
            keys += [unique["column_names"] for unique in [*inspector.get_unique_constraints(table), *inspector.get_indexes(table)] if unique.get("unique", True)]
            # A part of a longer key belongs to another table, where it is the whole key.
            columns |= {key[0] for key in keys if len(key) == 1 and key[0]}
            for column in sorted(columns):
                rows = handle.db.query(f"SELECT DISTINCT {quote_ident(column)} AS value FROM {quote_ident(table)} WHERE {quote_ident(column)} IN ({marks})", params)
                for row in rows:
                    found.setdefault(str(row["value"]), table)
    finally:
        handle.close()
    return found


async def _known_values(platform: PlatformContext, session: AsyncSession, definition: TaskDefinition, package: GymPackage, evidence: Evidence) -> Check:
    """Every record the golden solution names must be in the instructions or in an earlier result: otherwise an agent has to guess."""
    label = "The agent can find every record it needs"
    if not evidence.steps:
        return Check(id="known_values", group="solution", label=label, status="skip", detail="There is no golden solution to look at.")
    preview = evidence.preview
    seen = _squash(f"{preview.get('system_message') or definition.system_message} {definition.user_prompt} {json.dumps(preview.get('principal') or {}, ensure_ascii=False)}")
    described = {tool["name"]: _squash(json.dumps(tool, ensure_ascii=False)) for tool in preview.get("tools") or []}
    unseen: list[dict[str, Any]] = []
    for step in evidence.steps:
        for name, value in (step.get("arguments") or {}).items():
            for leaf in _leaves(value):
                for key in _keys_in(leaf):
                    if _squash(key) not in seen and _squash(key) not in described.get(step["tool_name"], ""):
                        unseen.append({"step": step["index"] + 1, "tool_name": step["tool_name"], "parameter": name, "value": key})
        seen += _squash(json.dumps(step.get("result") or {}, ensure_ascii=False))
    if unseen:
        # What no record has is not missing information: the id of a new record, for instance, is made up by the caller.
        _, snapshot_hash = await tasks.resolve_initial_state(platform, session, definition.initial_state, package)
        path = tasks.initial_path(platform, package, snapshot_hash, definition.initial_state)
        tables = await asyncio.to_thread(_records_with, path, sorted({item["value"] for item in unseen})[:200])
        unseen = [{**item, "table": tables[item["value"]]} for item in unseen if item["value"] in tables]
    if not unseen:
        return Check(id="known_values", group="solution", label=label, status="pass", detail="Every record the golden solution names is in the instructions or in an earlier result.")
    told = "; ".join(f"step {item['step']} uses {item['value']!r} (a record of {item['table']})" for item in unseen[:5])
    return Check(
        id="known_values",
        group="solution",
        label=label,
        status="warn",
        detail=f"Neither the instructions nor an earlier result show where these come from: {told}.",
        advice="Put the value into the request, or add the look-up that finds it to the golden solution.",
        data={"values": unseen[:50]},
    )


def _tool_names(definition: TaskDefinition, package: GymPackage) -> Check:
    label = "The request leaves the choice of tools to the agent"
    names = [name for name in package.registry.names() if re.search(r"[_.\-]|[a-z][A-Z]", name)]
    found = {
        place: [name for name in names if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text)]
        for place, text in (("The request", definition.user_prompt), ("The system message", definition.system_message))
    }
    told = [f"{place} names {_names(tools)}" for place, tools in found.items() if tools]
    if told:
        return Check(id="tool_names", group="request", label=label, status="warn", detail="; ".join(told) + ".", advice="Say what is wanted, not which tool to call. Choosing the tool is part of the task.")
    return Check(id="tool_names", group="request", label=label, status="pass", detail="No tool is named.")


def _placeholders(definition: TaskDefinition) -> Check:
    label = "Nothing is left unfinished"
    found = [f"{place}: {match.group(0)}" for place, text in (("request", definition.user_prompt), ("system message", definition.system_message)) for match in _PLACEHOLDERS.finditer(text)]
    if found:
        return Check(id="placeholders", group="request", label=label, status="fail", detail="Placeholders are still in the text: " + "; ".join(found[:5]) + ".", advice="Replace them with the real text.")
    return Check(id="placeholders", group="request", label=label, status="pass", detail="No placeholders in the request or the system message.")


def _room_for_detours(definition: TaskDefinition, solution: dict[str, Any] | None) -> Check | None:
    calls = len([step for step in (solution or {}).get("steps") or [] if step["tool_name"] != SUBMIT_TOOL_SPEC.name])
    if not calls:
        return None
    label, limits = "The limits leave room", definition.limits
    needed = max(calls + 2, round(calls * 1.5))
    tight = [name for name, allowed, least in (("tool calls", limits.max_tool_calls, needed), ("steps", limits.max_steps, needed + 1)) if allowed < least]
    detail = f"The golden solution needs {_count(calls, 'tool call')}; {limits.max_tool_calls} calls and {limits.max_steps} steps are allowed."
    if tight:
        return Check(id="limits", group="solution", label=label, status="warn", detail=detail, advice=f"Allow more {' and '.join(tight)}: an agent that looks something up once more than the golden solution would fail on the limit.")
    return Check(id="limits", group="solution", label=label, status="pass", detail=detail)


async def _unique(session: AsyncSession, definition: TaskDefinition, task_id: str) -> Check:
    label = "No other task asks the same"
    wording = " ".join(definition.user_prompt.lower().split())
    statement = select(Task.id, Task.name, Task.definition).where(Task.gym_id == definition.gym.id, Task.archived.is_(False), Task.id != task_id)
    start = definition.initial_state.model_dump(mode="json", exclude_none=True)
    twins = [
        (other_id, name)
        for other_id, name, data in (await session.execute(statement)).all()
        if " ".join(str(data.get("user_prompt") or "").lower().split()) == wording
        and {key: value for key, value in (data.get("initial_state") or {}).items() if value is not None} == start
    ]
    if twins:
        return Check(
            id="unique",
            group="request",
            label=label,
            status="warn",
            detail=f"The same request on the same database: {', '.join(name for _, name in twins[:3])}.",
            advice="In a benchmark the same task would count twice. Change one of them or delete it.",
            data={"tasks": [{"id": other_id, "name": name} for other_id, name in twins[:20]]},
        )
    return Check(id="unique", group="request", label=label, status="pass", detail="The request is unique among the tasks of this gym.")


# --------------------------------------------------------------------------- 5. the runs so far
async def _runs(session: AsyncSession, definition: TaskDefinition, task_id: str) -> tuple[list[Check], dict[str, Any]]:
    """What runs of this very version showed. Replays of the golden solution by the testing provider do not count."""
    statement = select(Run).where(Run.task_id == task_id, Run.is_scripted.is_(False), Run.status.in_(FINISHED)).order_by(Run.id.desc()).limit(MAX_RUNS)
    wanted, used, older = identity(definition), [], 0
    for run in (await session.scalars(statement)).all():
        try:
            same = identity(definition_of_run(run)) == wanted
        except Exception:  # noqa: BLE001 - written by an older version of the program
            same = False
        if same:
            used.append(run)
        else:
            older += 1
    solved = sum(1 for run in used if run.success)
    facts: dict[str, Any] = {"count": len(used), "solved": solved, "of_older_versions": older}
    if not used:
        detail = "No model has run this version of the task yet." + (f" {_count(older, 'run')} used an earlier version." if older else "")
        return [Check(id="run_results", group="runs", label="Models have tried it", status="info", detail=detail)], facts

    per_model: dict[str, list[bool]] = {}
    verdicts: dict[str, list[bool]] = {}
    broken: Counter[str] = Counter()
    for run in used:
        per_model.setdefault(run.model_display_name or run.model_label, []).append(bool(run.success))
        for result in (run.evaluation or {}).get("verifier_results") or []:
            if result.get("error"):
                broken[result["id"]] += 1
            elif result.get("deterministic", True) and result.get("required", True):
                verdicts.setdefault(result["id"], []).append(bool(result["passed"]))
    facts |= {
        "average_tool_calls": round(sum(run.tool_calls for run in used) / len(used), 1),
        "models": [{"name": name, "runs": len(results), "solved": sum(results)} for name, results in sorted(per_model.items())],
        "verifiers": [{"id": name, "runs": len(results), "passed": sum(results)} for name, results in verdicts.items()],
        "ended_by": dict(Counter(run.termination_reason or "unknown" for run in used)),
    }

    checks = []
    summary = f"{solved} of {_count(len(used), 'run')} solved it ({', '.join(f'{name}: {sum(r)} of {len(r)}' for name, r in sorted(per_model.items())[:4])})."
    if solved == 0 and len(used) >= 3:
        checks.append(Check(id="run_results", group="runs", label="Models have tried it", status="warn", detail=summary, advice="When nobody solves a task, the request, a verifier or a limit is often the reason. Look at one of the runs."))
    elif solved == len(used) >= 5:
        checks.append(Check(id="run_results", group="runs", label="Models have tried it", status="info", detail=summary + " Every run solved it, so the task does not show a difference between these models."))
    else:
        checks.append(Check(id="run_results", group="runs", label="Models have tried it", status="pass", detail=summary))

    stopped = sum(1 for run in used if run.termination_reason in LIMIT_REASONS)
    if stopped >= 2 and stopped * 3 >= len(used):
        checks.append(Check(id="run_limits", group="runs", label="Runs end by themselves", status="warn", detail=f"{stopped} of {_count(len(used), 'run')} ran into a limit.", advice="Raise the limit, or make the task smaller."))
    else:
        checks.append(Check(id="run_limits", group="runs", label="Runs end by themselves", status="pass", detail=f"{stopped} of {_count(len(used), 'run')} ran into a limit."))

    never = [name for name, results in verdicts.items() if len(results) >= 3 and not any(results)]
    others_pass = any(any(results) for name, results in verdicts.items() if name not in never)
    if broken:
        checks.append(Check(id="run_verifiers", group="runs", label="The verifiers worked in the runs", status="warn", detail=f"Could not give a verdict in some runs: {', '.join(f'{name} ({times}×)' for name, times in broken.items())}.", advice="Open one of these runs: the evaluation shows the error."))
    elif never and others_pass:
        checks.append(Check(id="run_verifiers", group="runs", label="The verifiers worked in the runs", status="warn", detail=f"No run ever passed {_names(never)}, although other verifiers passed.", advice="Does the request say what this verifier demands?"))
    else:
        checks.append(Check(id="run_verifiers", group="runs", label="The verifiers worked in the runs", status="pass", detail="Each verifier gave a verdict, and none refused every run." if not never else "Each verifier gave a verdict."))
    return checks, facts


# --------------------------------------------------------------------------- all together
def _names(items: list[str], most: int = 4) -> str:
    return ", ".join(items[:most]) + (f" and {len(items) - most} more" if len(items) > most else "")


def _count(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


async def examine(
    platform: PlatformContext, session: AsyncSession, definition: TaskDefinition, *, task_id: str, row: Task | None
) -> tuple[list[Check], dict[str, Any], Evidence]:
    """Carry out all checks. ``row`` is the stored task when it is the same version, so that its validation can be used.

    → the checks, the figures of the task, and what the reviewing model should see.
    """
    evidence = Evidence()
    checks, stored = await _validation(platform, session, definition, row)
    facts: dict[str, Any] = {"validation": "stored" if stored else "new"}
    if any(check.id in ("gym", "setup", "environment") and check.status == "fail" for check in checks):
        return checks, facts, evidence

    pinned, package = await tasks.pin_definition(platform, session, definition.model_copy(deep=True))
    evidence.preview = await tasks.preview_instructions(platform, session, definition.model_dump(mode="json"))
    solution: dict[str, Any] | None = None
    left_out: list[dict[str, Any]] = []
    if definition.oracle_solution:
        solution, evidence.changes, left_out = await _replay(platform, session, definition)
        evidence.steps = solution["steps"]
    if definition.verifiers:
        evidence.verifiers = (await workbench.try_verifiers(platform, session, definition.model_dump(mode="json")))["results"]

    extra = [
        await _known_values(platform, session, pinned, package, evidence),
        _room_for_detours(definition, solution),
        _each_verifier(evidence.verifiers, definition),
        _every_step_counts(solution, left_out),
        _allowed_changes(definition),
        _tool_names(definition, package),
        _placeholders(definition),
        await _unique(session, definition, task_id),
    ]
    run_checks, run_facts = await _runs(session, definition, task_id)
    checks += [check for check in extra if check is not None] + run_checks

    used = [step["tool_name"] for step in evidence.steps if step["tool_name"] != SUBMIT_TOOL_SPEC.name]
    verifiers = [verifier for verifier in definition.verifiers if verifier.type != "llm_judge"]
    facts |= {
        "solution_calls": len(used),
        "changing_calls": (solution or {}).get("writers", 0),
        "tools_used": len(set(used)),
        "tools_offered": len([tool for tool in evidence.preview.get("tools") or [] if tool["name"] != SUBMIT_TOOL_SPEC.name]),
        "rows_changed": evidence.changes.summary.total_changes if evidence.changes else 0,
        "tables_changed": len(evidence.changes.summary.tables) if evidence.changes else 0,
        "verifiers_required": len([verifier for verifier in verifiers if verifier.required]),
        "verifiers_optional": len([verifier for verifier in verifiers if not verifier.required]),
        "runs": run_facts,
    }
    return checks, facts, evidence
