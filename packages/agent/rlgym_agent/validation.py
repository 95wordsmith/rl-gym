"""Oracle validation (spec §10).

Every check runs through the *real* agent loop with the scripted (testing-only) provider on a
throwaway isolated database copy — the same code path a model run takes.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

from rlgym_core import (
    RunOutcome,
    StepType,
    TaskDefinition,
    TrajectoryStep,
    ValidationCheck,
    ValidationReport,
)
from rlgym_core.verifiers import PythonVerifier, iter_verifiers
from rlgym_envruntime import (
    EnvManager,
    EpisodeConfigError,
    GymNotFound,
    GymPackageError,
    UntrustedPackageError,
)
from rlgym_evaluation import PythonVerifierRunner, make_task_evaluator
from rlgym_providers import ScriptedAdapter, scripted_model_config

from .engine import EpisodeRunner, MemorySink


@dataclass
class ScriptedRun:
    outcome: RunOutcome
    steps: list[TrajectoryStep]
    evaluation: dict[str, Any] | None
    tool_results: list[TrajectoryStep] = field(default_factory=list)

    @property
    def gym_bugs(self) -> list[str]:
        return [bug for step in self.tool_results for bug in ((step.data or {}).get("gym_bugs") or [])]


#: The most characters of one tool output kept with a validation; longer outputs are cut, and say so.
GOLDEN_OUTPUT_LIMIT = 20_000


def golden_run(run: ScriptedRun) -> dict[str, Any]:
    """What the replay of an oracle solution did: each call, what was sent, what the tool returned, and the verdict.

    The task stores the solution as calls and arguments only. This is the other half, taken from the replay
    that the verdict rests on: a reader sees what every step answered and what the verifiers made of the end
    state, without running anything. Each output carries its SHA-256 (of the canonical JSON), also when it
    was too long to keep whole.
    """
    results = {step.tool_call_id: step for step in run.tool_results}
    steps: list[dict[str, Any]] = []
    for index, call in enumerate((s for s in run.steps if s.type == StepType.tool_call), start=1):
        result = results.get(call.tool_call_id)
        output: Any = result.result if result is not None and result.result is not None else (result.content if result is not None else None)
        text = json.dumps(output, ensure_ascii=False, sort_keys=True, default=str)
        entry: dict[str, Any] = {
            "step": index,
            "tool_name": call.tool_name,
            "arguments": call.arguments or {},
            "status": result.status if result is not None else "not_executed",
            "output_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "output_chars": len(text),
            "output_truncated": len(text) > GOLDEN_OUTPUT_LIMIT,
        }
        if entry["output_truncated"]:
            entry["output_text"] = text[:GOLDEN_OUTPUT_LIMIT]
        else:
            entry["output"] = output
        steps.append(entry)
    outcome = run.outcome
    verifiers = [
        {"id": r.get("id"), "type": r.get("type"), "description": r.get("description"), "passed": bool(r.get("passed")), "score": r.get("score"), "error": r.get("error")}
        for r in (run.evaluation or {}).get("verifier_results", [])
    ]
    return {
        "steps": steps,
        "success": outcome.success,
        "terminal_reward": outcome.terminal_reward,
        "termination_reason": outcome.termination_reason.value if outcome.termination_reason else None,
        "final_state_hash": outcome.final_state_hash,
        "verifier_results": verifiers,
    }


async def run_script(
    task: TaskDefinition,
    manager: EnvManager,
    script: list[dict[str, Any]],
    *,
    python_runner: PythonVerifierRunner | None = None,
    validate_outputs: bool = True,
    kind: str = "validation",
) -> ScriptedRun:
    """Replay ``script`` against a fresh isolated instance through the agent loop, then discard it."""
    model = scripted_model_config()
    evaluator = make_task_evaluator(task, python_runner=python_runner)
    env = await asyncio.to_thread(manager.create, task.gym.id, task.gym.version, kind=kind, evaluator=evaluator)
    sink = MemorySink()
    try:
        runner = EpisodeRunner(
            env=env,
            adapter=ScriptedAdapter(model, script),
            task=task,
            model=model,
            sink=sink,
            validate_outputs=validate_outputs,
            # Nobody looks at the changes after each single step, and on a large database they take most of the time.
            step_diff=False,
        )
        outcome = await runner.run()
        return ScriptedRun(
            outcome=outcome,
            steps=sink.steps,
            evaluation=runner.evaluation_report,
            tool_results=[s for s in sink.steps if s.type == StepType.tool_result],
        )
    finally:
        try:
            await asyncio.to_thread(env.close)
        finally:
            if env.instance_id:
                await asyncio.to_thread(manager.delete, env.instance_id)


def _leaves(value: Any) -> list[Any]:
    if isinstance(value, dict):
        return [leaf for item in value.values() for leaf in _leaves(item)]
    if isinstance(value, list):
        return [leaf for item in value for leaf in _leaves(item)]
    return [value]


def _mentionable(value: Any) -> str | None:
    """Argument values worth checking for leaks: identifiers and other non-trivial scalars."""
    if isinstance(value, bool) or value is None:
        return None
    text = str(value).strip()
    return text if len(text) >= 4 else None


def _identifier_like(text: str) -> bool:
    """Identifiers carry a digit (``tkt_000123``, ``HRC0000713``, a UUID); plain words are vocabulary."""
    return any(character.isdigit() for character in text)


def _result_values(content: str | None) -> set[str]:
    """Every complete field value a tool result showed (a word inside a longer text does not count)."""
    if not content:
        return set()
    try:
        document = json.loads(content)
    except ValueError:
        return {content.strip()}
    return {str(leaf).strip() for leaf in _leaves(document) if leaf is not None and not isinstance(leaf, bool)}


def _free_parameters(schema: dict[str, Any] | None) -> set[str] | None:
    """Top-level parameters whose values are *not* a closed vocabulary (enums and booleans cannot leak)."""
    if not schema:
        return None
    free: set[str] = set()
    for name, spec in (schema.get("properties") or {}).items():
        if not isinstance(spec, dict):
            free.add(name)
            continue
        items = spec.get("items") if isinstance(spec.get("items"), dict) else {}
        if "enum" in spec or "const" in spec or spec.get("type") == "boolean" or "enum" in items:
            continue
        free.add(name)
    return free


def prompt_hygiene(
    task: TaskDefinition, run: ScriptedRun | None, input_schemas: dict[str, dict[str, Any]] | None = None
) -> ValidationCheck:
    """Warn when the prompt contains identifiers the oracle had to *look up* (spec §10.5, non-blocking).

    A value counts as looked up when a tool result showed it — as the complete value of a field, not
    as a word inside a longer text — before the oracle first used it as an argument. Values the
    oracle uses straight away (ticket numbers the requester named, …) are givens. Ordinary language
    is never a leak: closed vocabularies (enum / boolean parameters, or values the parameter's own
    description spells out, such as "Impact level (high, medium, low)") and plain words without a
    digit ("Problem", "billing") are how a request is phrased, not identifiers to discover.
    """
    label = "Prompt does not leak values the agent must discover"
    prompt = f"{task.system_message}\n{task.user_prompt}".lower()
    in_prompt: list[str] = []
    discovered: list[str] = []
    used_before: set[str] = set()
    seen_results: set[str] = set()
    results = list(run.tool_results) if run is not None else []
    calls = [s for s in run.steps if s.type == StepType.tool_call] if run is not None else []
    for index, action in enumerate(task.oracle_solution or []):
        # Arguments as actually sent (references resolved) when the oracle run is available.
        arguments = action.arguments
        if index < len(calls) and calls[index].arguments is not None:
            arguments = calls[index].arguments or {}
        free = _free_parameters((input_schemas or {}).get(action.tool_name))
        properties = ((input_schemas or {}).get(action.tool_name) or {}).get("properties") or {}
        for name, value in arguments.items():
            if free is not None and name not in free:
                continue
            documented = str((properties.get(name) or {}).get("description") or "").lower() if isinstance(properties.get(name), dict) else ""
            for leaf in _leaves(value):
                text = _mentionable(leaf)
                if text is None:
                    continue
                key = text.lower()
                first_use = key not in used_before
                used_before.add(key)
                if documented and re.search(rf"(?<![\w-]){re.escape(key)}(?![\w-])", documented):
                    continue  # a value the parameter's own description spells out is vocabulary, not a discovery
                if key not in prompt:
                    continue
                if text not in in_prompt:
                    in_prompt.append(text)
                if first_use and _identifier_like(text) and text in seen_results and text not in discovered:
                    discovered.append(text)
        if index < len(results):
            seen_results |= _result_values(results[index].content)
    if discovered:
        return ValidationCheck(
            id="prompt_hygiene",
            label=label,
            status="warn",
            blocking=False,
            detail=(
                "The prompt contains value(s) the oracle solution looks up with a tool before using them: "
                + ", ".join(repr(v) for v in discovered)
                + ". If the agent is meant to discover these, remove them from the prompt."
            ),
            data={"discovered_values_in_prompt": discovered, "oracle_arguments_in_prompt": in_prompt},
        )
    return ValidationCheck(
        id="prompt_hygiene",
        label=label,
        status="pass",
        blocking=False,
        detail=(
            "No looked-up value appears in the prompt."
            + (f" Oracle arguments given in the prompt: {', '.join(repr(v) for v in in_prompt)}." if in_prompt else "")
        ),
        data={"discovered_values_in_prompt": [], "oracle_arguments_in_prompt": in_prompt},
    )


def collateral_check(task: TaskDefinition) -> ValidationCheck:
    label = "Collateral-damage check is active"
    active = task.collateral_verifiers()
    if active:
        ids = ", ".join(v.id for v in active)
        optional = [v.id for v in active if not v.required]
        if optional and len(optional) == len(active):
            return ValidationCheck(
                id="collateral_check",
                label=label,
                status="warn",
                blocking=False,
                detail=f"Collateral check present ({ids}) but not marked required, so collateral damage will not fail the task.",
            )
        return ValidationCheck(id="collateral_check", label=label, status="pass", detail=f"State-diff verifier(s) with an allowed-change set: {ids}.")
    if task.collateral_check_waived:
        return ValidationCheck(
            id="collateral_check",
            label=label,
            status="warn",
            blocking=False,
            detail="The author explicitly waived the collateral-damage check for this task.",
        )
    return ValidationCheck(
        id="collateral_check",
        label=label,
        status="fail",
        detail=(
            "No state_diff verifier with `allowed_changes` is present. Add one (it fails the task when the agent "
            "changes anything outside the allowed set) or explicitly waive it with `collateral_check_waived`."
        ),
    )


def _verifier_signature(evaluation: dict[str, Any] | None) -> list[tuple[str, bool, float, bool]]:
    if not evaluation:
        return []
    return [
        (r["id"], bool(r["passed"]), round(float(r["score"]), 9), bool(r.get("error")))
        for r in evaluation.get("verifier_results", [])
        if r.get("deterministic", True)
    ]


def _failed_summary(evaluation: dict[str, Any] | None) -> str:
    if not evaluation:
        return "no evaluation was produced"
    failed = [r for r in evaluation.get("verifier_results", []) if not r.get("passed") or r.get("error")]
    if not failed:
        return "all verifiers passed"
    return "; ".join(f"{r['id']}: {r.get('error') or r.get('explanation') or 'failed'}" for r in failed)


def _skip(check_id: str, label: str, why: str, *, blocking: bool = True) -> ValidationCheck:
    return ValidationCheck(id=check_id, label=label, status="skip", blocking=blocking, detail=why)


SOLVABLE = ("solvable", "Oracle solution reaches terminal reward 1.0")
NOT_TRIVIAL = ("not_trivial", "Verifiers fail on the untouched initial state")
DETERMINISTIC = ("deterministic", "Two oracle runs produce identical final states and verifier results")


async def validate_task(
    task: TaskDefinition,
    manager: EnvManager,
    *,
    python_runner: PythonVerifierRunner | None = None,
) -> ValidationReport:
    """Run the automatic oracle checks. ``report.valid`` ⇔ no blocking check failed or errored."""
    started = time.perf_counter()
    checks: list[ValidationCheck] = []
    gym_ref: str | None = None
    package_hash: str | None = None

    oracle_run: ScriptedRun | None = None

    def done() -> ValidationReport:
        valid = not any(c.blocking and c.status in ("fail", "error", "skip") for c in checks)
        return ValidationReport(
            valid=valid,
            checks=checks,
            definition_hash=task.definition_hash(),
            gym_ref=gym_ref,
            gym_package_hash=package_hash,
            duration_ms=round((time.perf_counter() - started) * 1000, 3),
            golden_run=golden_run(oracle_run) if oracle_run is not None else None,
        )

    try:
        package = manager.registry.get(task.gym.id, task.gym.version)
    except (GymNotFound, GymPackageError) as exc:
        checks.append(ValidationCheck(id="gym", label="Gym is available", status="error", detail=str(exc)))
        return done()
    gym_ref, package_hash = package.ref, package.package_hash

    oracle = [action.model_dump() for action in (task.oracle_solution or [])]
    unknown = sorted({a["tool_name"] for a in oracle} - set(package.registry.names()))
    deterministic_verifiers = [v for v in iter_verifiers(task.verifiers) if v.type != "llm_judge"]
    needs_sandbox = any(isinstance(v, PythonVerifier) for v in iter_verifiers(task.verifiers))

    if not oracle:
        checks.append(
            ValidationCheck(
                id="oracle_present",
                label="Oracle solution is present",
                status="fail",
                detail="The task has no oracle solution. Record or write the tool-call sequence that solves it.",
            )
        )
    elif unknown:
        checks.append(
            ValidationCheck(
                id="oracle_present",
                label="Oracle solution is present",
                status="fail",
                detail=f"The oracle solution calls tool(s) this gym does not have: {', '.join(unknown)}.",
            )
        )
    else:
        checks.append(ValidationCheck(id="oracle_present", label="Oracle solution is present", status="pass", detail=f"{len(oracle)} step(s)."))

    if not deterministic_verifiers:
        checks.append(
            ValidationCheck(
                id="verifiers_present",
                label="At least one deterministic verifier",
                status="fail",
                detail="The task has no deterministic verifier, so success can never be established.",
            )
        )
    elif needs_sandbox and python_runner is None:
        checks.append(
            ValidationCheck(
                id="verifiers_present",
                label="At least one deterministic verifier",
                status="error",
                detail="The task uses Python verifiers, which only run inside the sandbox, and the sandbox runner is not available.",
            )
        )
    else:
        checks.append(
            ValidationCheck(
                id="verifiers_present",
                label="At least one deterministic verifier",
                status="pass",
                detail=f"{len(deterministic_verifiers)} deterministic verifier(s).",
            )
        )

    if any(c.status != "pass" for c in checks):
        why = "Skipped because an earlier check did not pass."
        checks += [_skip(*SOLVABLE, why), _skip(*NOT_TRIVIAL, why), _skip(*DETERMINISTIC, why)]
    else:
        try:
            # 1. Solvable ---------------------------------------------------------------------------
            oracle_run = await run_script(task, manager, oracle, python_runner=python_runner)
            outcome = oracle_run.outcome
            failed_calls = [
                f"step {i + 1} {s.tool_name}: {(s.data or {}).get('error_code') or s.status}"
                for i, s in enumerate(oracle_run.tool_results)
                if s.status != "ok"
            ]
            reward = outcome.terminal_reward
            if outcome.error:
                checks.append(ValidationCheck(id=SOLVABLE[0], label=SOLVABLE[1], status="error", detail=str(outcome.error.get("message"))))
            elif outcome.termination_reason.value != "final_answer":
                checks.append(
                    ValidationCheck(
                        id=SOLVABLE[0],
                        label=SOLVABLE[1],
                        status="fail",
                        detail=(
                            f"The oracle run ended with `{outcome.termination_reason.value}` instead of a final answer "
                            f"(limits: {task.limits.model_dump()}; the oracle needs {len(oracle)} tool call(s) and {len(oracle) + 1} turn(s))."
                        ),
                    )
                )
            elif failed_calls:
                checks.append(
                    ValidationCheck(
                        id=SOLVABLE[0],
                        label=SOLVABLE[1],
                        status="fail",
                        detail="Oracle tool call(s) did not succeed: " + "; ".join(failed_calls) + ".",
                        data={"failed_calls": failed_calls},
                    )
                )
            elif not outcome.success or reward is None or abs(reward - 1.0) > 1e-9:
                checks.append(
                    ValidationCheck(
                        id=SOLVABLE[0],
                        label=SOLVABLE[1],
                        status="fail",
                        detail=f"Oracle run: success={outcome.success}, terminal reward={reward}. {_failed_summary(oracle_run.evaluation)}",
                        data={"terminal_reward": reward, "success": outcome.success},
                    )
                )
            else:
                checks.append(
                    ValidationCheck(
                        id=SOLVABLE[0],
                        label=SOLVABLE[1],
                        status="pass",
                        detail=f"Oracle replayed through the agent loop: {outcome.tool_calls} tool call(s), terminal reward 1.0.",
                        data={"final_state_hash": outcome.final_state_hash, "tool_calls": outcome.tool_calls},
                    )
                )

            # 2. Not trivially passing ----------------------------------------------------------------
            empty_run = await run_script(task, manager, [], python_runner=python_runner)
            if empty_run.outcome.error:
                checks.append(
                    ValidationCheck(id=NOT_TRIVIAL[0], label=NOT_TRIVIAL[1], status="error", detail=str(empty_run.outcome.error.get("message")))
                )
            elif empty_run.outcome.success:
                checks.append(
                    ValidationCheck(
                        id=NOT_TRIVIAL[0],
                        label=NOT_TRIVIAL[1],
                        status="fail",
                        detail=(
                            "The verifiers pass on the untouched initial state, so an agent that does nothing would "
                            "succeed. Tighten the verifiers so they depend on the changes the task requires."
                        ),
                    )
                )
            else:
                checks.append(
                    ValidationCheck(
                        id=NOT_TRIVIAL[0],
                        label=NOT_TRIVIAL[1],
                        status="pass",
                        detail=f"With no actions the task fails (terminal reward {empty_run.outcome.terminal_reward}).",
                        data={"terminal_reward": empty_run.outcome.terminal_reward},
                    )
                )

            # 3. Deterministic ------------------------------------------------------------------------
            second = await run_script(task, manager, oracle, python_runner=python_runner)
            same_state = second.outcome.final_state_hash == oracle_run.outcome.final_state_hash
            same_verifiers = _verifier_signature(second.evaluation) == _verifier_signature(oracle_run.evaluation)
            if second.outcome.error:
                checks.append(
                    ValidationCheck(id=DETERMINISTIC[0], label=DETERMINISTIC[1], status="error", detail=str(second.outcome.error.get("message")))
                )
            elif same_state and same_verifiers and second.outcome.final_state_hash:
                checks.append(
                    ValidationCheck(
                        id=DETERMINISTIC[0],
                        label=DETERMINISTIC[1],
                        status="pass",
                        detail=f"Both runs ended in state {second.outcome.final_state_hash[:16]}… with identical verifier results.",
                    )
                )
            else:
                problems = []
                if not same_state:
                    problems.append(
                        f"final state hashes differ ({str(oracle_run.outcome.final_state_hash)[:16]}… vs {str(second.outcome.final_state_hash)[:16]}…)"
                    )
                if not same_verifiers:
                    problems.append("verifier results differ")
                checks.append(
                    ValidationCheck(
                        id=DETERMINISTIC[0],
                        label=DETERMINISTIC[1],
                        status="fail",
                        detail="Two identical oracle runs diverged: " + "; ".join(problems) + ". A tool is using wall-clock time, random ids or unordered iteration.",
                    )
                )
        except (EpisodeConfigError, UntrustedPackageError, GymPackageError) as exc:
            checks.append(ValidationCheck(id="environment", label="Environment can be initialised", status="error", detail=str(exc)))

    # 4. Collateral check active; 5. prompt hygiene ----------------------------------------------------
    checks.append(collateral_check(task))
    schemas = {name: package.registry.input_schema(name) for name in package.registry.names()}
    checks.append(prompt_hygiene(task, oracle_run, schemas))
    if oracle_run is not None and oracle_run.gym_bugs:
        checks.append(
            ValidationCheck(
                id="gym_output_schemas",
                label="Tool outputs match their declared schemas",
                status="warn",
                blocking=False,
                detail="Gym bug(s) found while replaying the oracle: " + "; ".join(sorted(set(oracle_run.gym_bugs))[:5]),
            )
        )
    return done()


def validate_task_sync(task: TaskDefinition, manager: EnvManager, *, python_runner: PythonVerifierRunner | None = None) -> ValidationReport:
    """Blocking wrapper for scripts and tests that are not already inside an event loop."""
    return asyncio.run(validate_task(task, manager, python_runner=python_runner))
