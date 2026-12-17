"""The task workbench: build and prove a task before any model runs it (D-68).

The task form works on a *draft* - the definition as it is on screen, saved or not, complete or not. The
workbench gives that draft

* a **working copy**: a private copy of the starting database the draft names, with its acting user, clock
  and tool policy. The author solves the task there; the calls become the golden solution;
* a **trial of the verifiers**: each one is run on the untouched database and again after the golden
  solution. A verifier that proves something fails before and passes after;
* a **suggestion** for verifiers, read off the changes the golden solution makes;
* the **full validation** of the unsaved task, the same one that runs after saving.

Nothing here touches a seed database, a run or a saved task.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from typing import Any

from pydantic import TypeAdapter, ValidationError
from rlgym_agent import episode_config_for, validate_task
from rlgym_core import EpisodeConfig, InitialStateRef, StateDiff, TaskDefinition, ToolCallAction
from rlgym_core.verifiers import Verifier, VerifierResult, iter_verifiers
from rlgym_envruntime import SUBMIT_TOOL_SPEC, Environment, EpisodeConfigError, GymPackage
from rlgym_providers import FatalModelError, resolve_references
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import new_id, utcnow
from ..db_mgmt import instances
from ..errors import Conflict, Invalid, NotFound
from ..models import EnvInstance, User
from . import service
from .validation import validation_slots

KIND = "workbench"
#: Working copies kept per person. Opening another one removes the one that was not used for the longest time.
MAX_COPIES = 5
#: Trials (scratch copies of a database) computing at the same time in one process.
MAX_PARALLEL = 2
#: The parts of a draft that decide what its working copy looks like.
SETUP_FIELDS = ("gym", "initial_state", "acting_principal_override", "episode", "tool_policy")

_VERIFIER: TypeAdapter[Any] = TypeAdapter(Verifier)


# --------------------------------------------------------------------------- drafts
def _parse(data: Any, *, parts: tuple[str, ...]) -> TaskDefinition:
    """The draft as a definition, reduced to its setup and the named ``parts``.

    What the author has not written yet gets a neutral value, and the verifiers are always left out: one
    half-written verifier must not keep anyone from trying a tool.
    """
    if not isinstance(data, dict):
        raise Invalid("The task definition must be a JSON object.")
    if not (data.get("gym") or {}).get("id"):
        raise Invalid("Choose a gym first.", details={"field": "gym"})
    payload = {key: data[key] for key in (*SETUP_FIELDS, *parts) if data.get(key) is not None}
    payload["name"] = str(data.get("name") or "").strip() or "Draft"
    payload["user_prompt"] = str(data.get("user_prompt") or "").strip() or "(not written yet)"
    return service.parse_definition(payload)


def trial_config(definition: TaskDefinition) -> EpisodeConfig:
    """The task's own user, clock and tool policy - but a person trying things out does not run into its limits."""
    config = episode_config_for(definition, validate_outputs=True)
    return config.model_copy(update={"limits": instances.EXPLORER_LIMITS, "enable_submit_tool": False})


async def prepare(
    platform: PlatformContext, session: AsyncSession, data: Any, *, parts: tuple[str, ...] = ("oracle_solution",)
) -> tuple[TaskDefinition, GymPackage, InitialStateRef]:
    definition, package = await service.pin_definition(platform, session, _parse(data, parts=parts))
    ref, _ = await service.resolve_initial_state(platform, session, definition.initial_state, package)
    return definition, package, ref


def _slots(platform: PlatformContext) -> asyncio.Semaphore:
    return platform.extras.setdefault("workbench_slots", asyncio.Semaphore(MAX_PARALLEL))


# --------------------------------------------------------------------------- running the golden solution
def run_solution(env: Environment, definition: TaskDefinition) -> dict[str, Any]:
    """Execute the solution's steps in order and stop at the first one that is refused."""
    steps: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    failed: int | None = None
    for index, action in enumerate(definition.oracle_solution or []):
        entry: dict[str, Any] = {"index": index, "tool_name": action.tool_name, "status": "not_run"}
        steps.append(entry)
        if failed is not None:
            continue
        if action.tool_name == SUBMIT_TOOL_SPEC.name:  # it would only end the episode
            entry.update(status="ok", arguments=action.arguments, result={"ok": True, "data": {"submitted": True}})
            results.append(entry["result"])
            continue
        try:
            arguments = resolve_references(action.arguments, results)
        except FatalModelError as exc:
            entry.update(status="error", error_code="REFERENCE", message=str(exc).removeprefix("scripted "))
            failed = index
            continue
        outcome = env.step(ToolCallAction(tool_name=action.tool_name, arguments=arguments), summarize=False)
        wire = outcome.observation.data if isinstance(outcome.observation.data, dict) else {}
        results.append(wire)
        entry.update(status=outcome.info.tool_status or "error", arguments=arguments, result=wire, duration_ms=outcome.info.duration_ms)
        if entry["status"] != "ok":
            entry.update(error_code=outcome.info.error_code, message=(wire.get("error") or {}).get("message") or "The call was refused.")
            failed = index
    return {"steps": steps, "completed": failed is None, "failed_step": failed}


# --------------------------------------------------------------------------- the working copy
async def _own_copy(session: AsyncSession, actor: User, instance_id: str | None) -> EnvInstance | None:
    row = await session.get(EnvInstance, instance_id) if instance_id else None
    return row if row is not None and row.kind == KIND and row.status != "deleted" and row.created_by == actor.id else None


async def _make_room(platform: PlatformContext, session: AsyncSession, actor: User) -> None:
    statement = (
        select(EnvInstance)
        .where(EnvInstance.kind == KIND, EnvInstance.status != "deleted", EnvInstance.created_by == actor.id)
        .order_by(EnvInstance.last_used_at.desc())
        .offset(MAX_COPIES - 1)
    )
    for row in (await session.scalars(statement)).all():
        await instances.delete_instance(platform, session, row.id)


async def start(
    platform: PlatformContext, session: AsyncSession, actor: User, data: Any, *, instance_id: str | None = None, with_solution: bool = True
) -> dict[str, Any]:
    """Make the draft's working copy, or start the one it already has again.

    The copy begins as the untouched starting database. ``with_solution`` then runs the golden solution on it.
    """
    definition, package, ref = await prepare(platform, session, data, parts=("oracle_solution",) if with_solution else ())
    config = trial_config(definition)
    row = await _own_copy(session, actor, instance_id)
    if row is not None and (row.gym_id, row.gym_version) != (package.id, package.version):
        await instances.delete_instance(platform, session, row.id)
        row = None
    created = row is None
    if row is None:
        await _make_room(platform, session, actor)
        row = EnvInstance(
            id=f"env_{new_id().lower()}",
            gym_id=package.id,
            gym_version=package.version,
            kind=KIND,
            label=f"Workbench — {definition.name}"[:200],
            created_by=actor.id,
        )

    def begin(env: Environment) -> dict[str, Any]:
        env.reset(seed=definition.episode.seed, initial_state=ref, episode_config=config)
        replay = run_solution(env, definition) if with_solution else {"steps": [], "completed": True, "failed_step": None}
        return {"episode": instances.episode_info(env), "solution": replay, "changes": env.diff(max_rows=1).summary.model_dump(mode="json")}

    def create() -> dict[str, Any]:
        env = platform.envs.create(package.id, package.version, instance_id=row.id, kind=KIND, label=row.label)
        try:
            return begin(env)
        except BaseException:
            env.release()
            platform.envs.delete(row.id)
            raise
        finally:
            env.release()

    try:
        if created:
            result = await asyncio.to_thread(create)
            session.add(row)
        else:
            result = await instances.with_env(platform, row.id, None, begin)
            row.status, row.last_used_at = "active", utcnow()
    except NotFound:
        # The copy's file is gone (clean-up, another machine): forget it and make a new one.
        row.status = "deleted"
        await session.flush()
        return await start(platform, session, actor, data, with_solution=with_solution)
    except EpisodeConfigError as exc:
        raise Invalid(str(exc)) from exc
    await session.flush()
    return {"instance": instances.serialize(row), **result}


async def on_scratch_copy(
    platform: PlatformContext, definition: TaskDefinition, package: GymPackage, ref: InitialStateRef, work: Callable[[str], dict[str, Any]]
) -> dict[str, Any]:
    """Run blocking ``work(instance_id)`` on a fresh copy that is thrown away afterwards."""
    config = trial_config(definition)

    def run() -> dict[str, Any]:
        env = platform.envs.create(package.id, package.version, kind="validation")
        instance_id = env.instance_id
        try:
            try:
                env.reset(seed=definition.episode.seed, initial_state=ref, episode_config=config)
            except EpisodeConfigError as exc:
                raise Invalid(str(exc)) from exc
            finally:
                env.release()
            return work(instance_id)
        finally:
            platform.envs.delete(instance_id)

    async with _slots(platform):
        return await asyncio.to_thread(run)


def solve(platform: PlatformContext, instance_id: str, definition: TaskDefinition) -> tuple[dict[str, Any], StateDiff]:
    env = platform.envs.open(instance_id)
    try:
        return run_solution(env, definition), env.diff(max_rows=400)
    finally:
        env.release()


# --------------------------------------------------------------------------- trying the verifiers
def _is_guard(verifier: Any) -> bool:
    """Verifiers that watch for something unwanted: passing before anything was done is what they should do."""
    if verifier.type == "state_diff":
        return not verifier.expected_changes
    if verifier.type == "tool_output":
        return verifier.called is False or verifier.count == 0
    if verifier.type == "composite":
        return verifier.op == "not" or all(_is_guard(child) for child in verifier.verifiers)
    return False


def verdict(verifier: Any, before: VerifierResult | None, after: VerifierResult | None, *, solution: dict[str, Any] | None) -> tuple[str, str]:
    """What the two trials say about a verifier: ``(verdict, advice)``."""
    if verifier.type == "llm_judge":
        return "not_run", "A model gives this opinion after a real run. It is not asked here, and it never decides success."
    crashed = next((result for result in (after, before) if result is not None and result.error), None)
    if crashed is not None:
        return "error", "The verifier itself does not work. Fix the problem below and run it again."
    if solution is None or not solution["steps"]:
        if before is not None and before.passed and not _is_guard(verifier):
            return "always_passes", "It passes although nothing was done yet, so it would accept an agent that does nothing."
        return "no_solution", "Tested on the untouched database only. Record a golden solution to see whether it passes when the task is solved."
    if not solution["completed"]:
        return "solution_failed", f"Step {solution['failed_step'] + 1} of the golden solution failed. Repair the solution, then run this verifier again."
    assert before is not None and after is not None
    if after.passed and not before.passed:
        return "works", "Fails before and passes after the golden solution: it tells a solved task from an unsolved one."
    if after.passed:
        if _is_guard(verifier):
            return "guard", "Passes before and after the golden solution, as a guard should: it only reacts to something unwanted."
        return "always_passes", "Passes before and after the golden solution, so it does not prove that the task was done. Fine as a guard; otherwise make it stricter."
    if before.passed:
        return "inverted", "Passes on the untouched database and fails after the golden solution: it rejects what the solution does."
    return "fails", "Fails even after the golden solution. Compare expected and actual: either the verifier or the solution is wrong."


def _usable_verifiers(
    data: dict[str, Any], wanted: list[str] | None, definition: TaskDefinition, package: GymPackage
) -> tuple[list[tuple[int, Any]], list[dict[str, Any]]]:
    """Check every verifier on its own: ``(usable, entries for the ones that are not filled in correctly)``."""
    usable: list[tuple[int, Any]] = []
    broken: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, raw in enumerate(data.get("verifiers") or []):
        given = str(raw.get("id") or "") if isinstance(raw, dict) else ""
        if wanted is not None and given not in wanted:
            continue
        label = given or f"verifier {index + 1}"
        try:
            verifier = _VERIFIER.validate_python(raw)
            ids = [item.id for item in iter_verifiers([verifier])]
            twice = next((name for name in ids if name in seen or ids.count(name) > 1), None)
            if twice:
                raise Invalid(f"Two verifiers have the id {twice!r}. Give each one its own.")
            alone = definition.model_copy(update={"verifiers": [verifier], "oracle_solution": None})
            problems = [problem.removeprefix("verifiers.") for problem in service.gym_problems(alone, package) if problem.startswith("verifiers.")]
            if problems:
                raise Invalid("; ".join(problems))
            seen.update(ids)
        except (ValidationError, Invalid) as exc:
            if isinstance(exc, ValidationError):
                # The tagged union puts the verifier's type into the location: ("sql", "query").
                faults = [(".".join(str(part) for part in error["loc"][1:]), error["msg"]) for error in exc.errors(include_url=False, include_input=False)]
                message = "; ".join(f"{path}: {text}" if path else text for path, text in faults[:4])
            else:
                message = exc.message
            kind = raw.get("type") if isinstance(raw, dict) else None
            broken.append({"id": label, "index": index, "type": kind, "verdict": "invalid", "advice": message, "before": None, "after": None, "now": None})
            continue
        usable.append((index, verifier))
    return usable, broken


async def try_verifiers(
    platform: PlatformContext, session: AsyncSession, data: Any, *, verifier_ids: list[str] | None = None, instance_id: str | None = None
) -> dict[str, Any]:
    """Run the draft's verifiers (all, or the ones named).

    Without ``instance_id``: on the untouched starting database and after the golden solution, on a scratch
    copy. With it: on that working copy as it is now, for instance after a deliberate mistake.
    """
    definition, package, ref = await prepare(platform, session, data, parts=("oracle_solution", "success_criteria", "reward", "stop_on_completion"))
    usable, broken = _usable_verifiers(data, verifier_ids, definition, package)
    if verifier_ids is not None and not usable and not broken:
        raise NotFound("The task has no verifier with that id.")
    definition.verifiers = [verifier for _, verifier in usable]
    if instance_id is not None:
        row = await instances.get_row(session, instance_id)
        if row.kind not in instances.OWN_KINDS:
            raise Conflict("Verifiers can be tried on a working copy, not on the database of a run.")

    def evaluate(target: str) -> dict[str, Any]:
        return service.dry_run(platform, definition, package, "", target)["report"]

    def before_and_after(scratch: str) -> dict[str, Any]:
        before = evaluate(scratch)
        solution, _ = solve(platform, scratch, definition)
        after = evaluate(scratch) if solution["steps"] and solution["completed"] else None
        return {"before": before, "after": after, "solution": solution}

    if instance_id is not None:
        async with _slots(platform), instances.instance_lock(platform, instance_id):
            outcome: dict[str, Any] = {"now": await asyncio.to_thread(evaluate, instance_id), "solution": None}
    else:
        outcome = await on_scratch_copy(platform, definition, package, ref, before_and_after)

    def result_of(report: dict[str, Any] | None, verifier_id: str) -> VerifierResult | None:
        found = next((item for item in (report or {}).get("verifier_results", []) if item["id"] == verifier_id), None)
        return VerifierResult.model_validate(found) if found else None

    entries = list(broken)
    for index, verifier in usable:
        results = {key: result_of(outcome.get(key), verifier.id) for key in ("before", "after", "now")}
        if instance_id is not None:
            now = results["now"]
            state = "error" if now is not None and now.error else "passes" if now is not None and now.passed else "not_run" if verifier.type == "llm_judge" else "fails"
            advice = {
                "error": "The verifier itself does not work. Fix the problem below and run it again.",
                "passes": "Passes on the working copy as it is now.",
                "not_run": "A model gives this opinion after a real run. It is not asked here.",
                "fails": "Fails on the working copy as it is now.",
            }[state]
        else:
            state, advice = verdict(verifier, results["before"], results["after"], solution=outcome["solution"])
        entries.append({"id": verifier.id, "index": index, "type": verifier.type, "verdict": state, "advice": advice, **{key: value.model_dump(mode="json") if value else None for key, value in results.items()}})
    entries.sort(key=lambda entry: entry["index"])

    def summary(report: dict[str, Any] | None) -> dict[str, Any] | None:
        return {"success": report["success"], "terminal_reward": report["terminal_reward"]} if report else None

    everything = verifier_ids is None and not broken and bool(usable)
    return {
        "against": "working_copy" if instance_id is not None else "golden_solution",
        "results": entries,
        "solution": outcome["solution"],
        "task": {key: summary(outcome.get(key)) for key in ("before", "after", "now")} if everything else None,
    }


# --------------------------------------------------------------------------- suggesting verifiers
#: Bookkeeping that follows from a change: it is allowed, but never demanded.
_SIDE_TABLE = re.compile(r"(?i)(audit|event|log|history|activit|journal|outbox)")
_BOOKKEEPING = re.compile(r"(?i)(^|_)(updated|modified|changed|created|timestamp|version|revision|etag|last)(_|$)|_at$|At$|(Time|Timestamp)$")
_TIME_VALUE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")
_DATE_VALUE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
#: More changes than this are summed up by the collateral check alone: nobody would proof-read the list.
MAX_EXPECTED = 30


def _text(value: Any) -> str:
    return str(value).strip().lower()


class _Judgement:
    """Which values of a changed row another correct solution would have to produce as well."""

    def __init__(self, prompt: str, solution: list[dict[str, Any]]) -> None:
        self.prompt = prompt.lower()
        self.given = {_text(leaf) for step in solution for leaf in _leaves(step.get("arguments"))}

    def chosen(self, value: Any) -> bool:
        """The author asked for exactly this value: it is an argument of the solution or stands in the prompt."""
        return _text(value) in self.given or (len(_text(value)) > 2 and _text(value) in self.prompt)

    def free_text(self, value: Any) -> bool:
        """Text an agent phrases in its own way: several words that the prompt does not dictate."""
        return isinstance(value, str) and (len(value) > 80 or "\n" in value or len(value.split()) > 2) and _text(value) not in self.prompt

    def demands(self, column: str, value: Any) -> bool:
        if value is None or isinstance(value, (dict, list, bytes)) or (isinstance(value, str) and not value.strip()):
            return False
        if self.free_text(value):
            return False
        if self.chosen(value):
            return True
        if _BOOKKEEPING.search(column) or isinstance(value, float):
            return False
        if isinstance(value, str):
            # Generated ids and clock times differ between correct solutions. A status such as "resolved" does not,
            # nor does a plain date: the environment's clock starts at the same moment in every episode.
            if _DATE_VALUE.match(value):
                return True
            return not any(character.isdigit() for character in value) and value.lstrip()[:1] not in ("[", "{") and not _TIME_VALUE.match(value)
        return True

    def new_value(self, column: str, value: Any) -> Any:
        """What an updated column must hold: the exact value where it is determined, otherwise that it was filled in."""
        if value is None:
            return {"is_null": True}
        return value if self.demands(column, value) else {"not_null": True}


def _leaves(value: Any) -> list[Any]:
    if isinstance(value, dict):
        return [leaf for item in value.values() for leaf in _leaves(item)]
    if isinstance(value, list):
        return [leaf for item in value for leaf in _leaves(item)]
    return [value]


def suggest_verifiers(diff: StateDiff, *, prompt: str = "", solution: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Two verifiers that describe the golden solution's changes: what must happen, and that nothing else did.

    They are a draft for the author to read, not a verdict. Only what every correct solution has in common is
    demanded: not time stamps, generated ids, side effects such as audit entries, or text in the agent's own words.
    """
    judge = _Judgement(prompt, solution or [])
    expected: list[dict[str, Any]] = []
    inserts: dict[str, dict[str, Any]] = {}
    allowed: dict[str, dict[str, Any]] = {}
    for change in diff.changes:
        row, side_effect = change.row, bool(_SIDE_TABLE.search(change.table))
        if change.op == "insert":
            keys = {name for name, value in row.items() if value == change.pk and not judge.chosen(value)}
            links = {name: value for name, value in row.items() if name not in keys and isinstance(value, (str, int)) and not isinstance(value, bool) and re.search(r"(?i)(_id|_key|_number|_ref|Id)$", name) and judge.chosen(value)}
            entry = allowed.setdefault(f"insert {change.table} {sorted(links)}", {"table": change.table, "ops": ["insert"], "where": {name: {"in": []} for name in sorted(links)}})
            for name, value in links.items():
                if value not in entry["where"][name]["in"]:
                    entry["where"][name]["in"].append(value)
            if side_effect:
                continue
            where = {name: value for name, value in row.items() if name not in keys and judge.demands(name, value)}
            wordy = any(judge.free_text(value) for value in row.values())
            found = inserts.get(f"{change.table} {where!r}")
            if found is None:
                inserts[f"{change.table} {where!r}"] = found = {"table": change.table, "op": "insert", "count": 0, "wordy": wordy, "where": where}
                expected.append(found)
            found["count"] += 1
            found["wordy"] = found["wordy"] or wordy
            continue
        columns = sorted(change.changed_columns) if change.op == "update" else []
        entry = allowed.setdefault(f"{change.op} {change.table} {columns}", {"table": change.table, "ops": [change.op], "pk": [], **({"columns": columns} if columns else {})})
        entry["pk"].append(change.pk)
        if side_effect:
            continue
        if change.op == "delete":
            expected.append({"table": change.table, "op": "delete", "pk": change.pk})
        else:
            fields = {name: {"to": judge.new_value(name, row.get(name))} for name in columns if not _BOOKKEEPING.search(name) or judge.chosen(row.get(name))}
            if fields:
                expected.append({"table": change.table, "op": "update", "pk": change.pk, "fields": fields})
    if not diff.changes:
        return _suggest_for_lookups(solution or [])
    for item in inserts.values():
        # Written text may reasonably be split over two entries; a record such as a refund may not exist twice.
        item["count"] = {"gte": item["count"]} if item.pop("wordy") else item["count"]
        if not item["where"]:
            del item["where"]
    for item in allowed.values():
        if item.get("where") == {}:
            del item["where"]
    suggestions: list[dict[str, Any]] = []
    if expected and len(expected) <= MAX_EXPECTED and not diff.truncated:
        suggestions.append(
            {
                "id": "expected_changes",
                "type": "state_diff",
                "description": "The changes the task asks for were made.",
                "required": True,
                "weight": 1.0,
                "failure_message": "At least one of the required changes is missing or wrong.",
                "expected_changes": expected,
                "allowed_changes": None,
            }
        )
    suggestions.append(
        {
            "id": "no_collateral_damage",
            "type": "state_diff",
            "description": "Nothing changed outside the set of changes this task allows.",
            "required": True,
            "weight": 1.0,
            "failure_message": "The agent changed records outside the allowed set (collateral damage).",
            "expected_changes": [],
            "allowed_changes": list(allowed.values()),
        }
    )
    return [_VERIFIER.validate_python(item).model_dump(mode="json", exclude_none=True) for item in suggestions]


def _suggest_for_lookups(solution: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A solution that changes nothing can only be recognised by what it looked up."""
    looked_up = next((step for step in reversed(solution) if step["status"] == "ok" and step["tool_name"] != SUBMIT_TOOL_SPEC.name), None)
    if looked_up is None:
        return []
    items = [
        {
            "id": "answer_looked_up",
            "type": "tool_output",
            "description": "The record the answer is based on was looked up.",
            "tool_name": looked_up["tool_name"],
            "called": True,
            "arguments_match": looked_up.get("arguments") or None,
            "failure_message": f"{looked_up['tool_name']} was never called with the expected arguments.",
        },
        {
            "id": "no_collateral_damage",
            "type": "state_diff",
            "description": "Nothing was changed: the task only asks for information.",
            "allowed_changes": [],
            "failure_message": "The agent changed records although the task only asks for information.",
        },
    ]
    return [_VERIFIER.validate_python(item).model_dump(mode="json", exclude_none=True) for item in items]


async def suggest(platform: PlatformContext, session: AsyncSession, data: Any) -> dict[str, Any]:
    """Run the golden solution on a scratch copy and describe its changes as verifiers."""
    definition, package, ref = await prepare(platform, session, data)
    if not definition.oracle_solution:
        raise Invalid("Record the golden solution first: the suggestion is read off the changes it makes.", details={"field": "oracle_solution"})

    def work(scratch: str) -> dict[str, Any]:
        solution, diff = solve(platform, scratch, definition)
        if not solution["completed"]:
            step = solution["steps"][solution["failed_step"]]
            raise Invalid(f"Step {solution['failed_step'] + 1} of the golden solution ({step['tool_name']}) failed: {step['message']}")
        verifiers = suggest_verifiers(diff, prompt=definition.user_prompt, solution=solution["steps"])
        return {"verifiers": verifiers, "changes": diff.summary.model_dump(mode="json"), "truncated": diff.truncated}

    return await on_scratch_copy(platform, definition, package, ref, work)


# --------------------------------------------------------------------------- everything at once
async def check(platform: PlatformContext, session: AsyncSession, data: Any) -> dict[str, Any]:
    """The full validation of the draft, without saving it: the same checks a saved task goes through."""
    definition, package = await service.pin_definition(platform, session, service.parse_definition(data))
    problems = service.gym_problems(definition, package)
    if problems:
        raise Invalid("; ".join(problems), details={"problems": problems})
    definition.initial_state, _ = await service.resolve_initial_state(platform, session, definition.initial_state, package)
    async with validation_slots(platform):
        report = await validate_task(definition, platform.envs, python_runner=platform.python_runner)
    return report.model_dump(mode="json")
