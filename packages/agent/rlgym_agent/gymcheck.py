"""Whole-package gym validation (spec §17 step 2, §20).

One pipeline for every entry point: pytest for the built-in gyms, ``gymctl validate``, the gym
registration wizard and — for uploaded packages — the sandbox harness, which runs this same function
*inside the container* because steps 4–8 execute the package's code.
"""

from __future__ import annotations

import inspect
import time
from collections import Counter
from collections.abc import Callable
from typing import Any

from rlgym_core import GymValidationReport, InitialStateRef, ValidationCheck
from rlgym_envruntime import (
    EnvManager,
    EpisodeConfigError,
    GymPackage,
    GymPackageError,
    describe_schema,
    integrity_problems,
    sqlite_session,
)
from rlgym_envruntime.testing import coverage_problems, run_tool_cases, run_tool_suite
from rlgym_evaluation import PythonVerifierRunner

from .validation import validate_task

#: What the platform demands of its own built-in gyms (spec §8); uploads only need ≥ 1 oracle task.
BUILTIN_MIN_TASKS = {"easy": 3, "medium": 3, "hard": 2}
BUILTIN_MIN_ROWS = 300
MAX_LISTED = 12

Progress = Callable[[str, str], None]


def _check(check_id: str, label: str, problems: list[str], *, ok_detail: str = "", blocking: bool = True, data: dict[str, Any] | None = None) -> ValidationCheck:
    if not problems:
        return ValidationCheck(id=check_id, label=label, status="pass", blocking=blocking, detail=ok_detail, data=data)
    shown = problems[:MAX_LISTED]
    more = f" (+{len(problems) - len(shown)} more)" if len(problems) > len(shown) else ""
    return ValidationCheck(
        id=check_id,
        label=label,
        status="fail" if blocking else "warn",
        blocking=blocking,
        detail="; ".join(shown) + more,
        data={**(data or {}), "problems": problems},
    )


def static_checks(package: GymPackage, *, strict: bool = False) -> list[ValidationCheck]:
    """Checks that need no code execution (safe for untrusted packages outside the sandbox)."""
    checks: list[ValidationCheck] = [
        ValidationCheck(
            id="manifest",
            label="Manifest and file layout are valid",
            status="pass",
            detail=f"{package.ref} ({len(package.registry)} tools), package hash {package.package_hash[:16]}…",
        )
    ]

    problems = list(package.registry.check_schemas())
    for tool in package.registry:
        properties = (tool.input_schema.get("properties") or {}) if isinstance(tool.input_schema, dict) else {}
        if len(tool.description.strip()) < 20:
            problems.append(f"{tool.name}: description is too short to tell a model when to use the tool")
        if tool.paginated and not {"page", "page_size"} <= set(properties):
            problems.append(f"{tool.name}: marked paginated but input_schema lacks page / page_size")
        if tool.input_schema.get("additionalProperties") is not False:
            problems.append(f"{tool.name}: input_schema must set additionalProperties to false so unknown arguments are rejected")
        if tool.output_schema is None:
            problems.append(f"{tool.name}: output_schema is missing")
    checks.append(_check("tool_schemas", "Tool schemas are well-formed", problems, ok_detail=f"{len(package.registry)} tool definitions checked."))

    readme = package.readme.strip() if package.manifest.docs else ""
    checks.append(
        _check(
            "readme",
            "README is present",
            [] if len(readme) >= 200 else [f"{package.manifest.docs or 'README.md'} is missing or too short to document the gym (needs at least 200 characters)"],
            ok_detail=f"{len(readme)} characters.",
        )
    )
    checks.append(
        _check(
            "instructions",
            "Environment instructions are present",
            [] if package.instructions else ["environment.instructions is empty; agents get no description of the environment's rules"],
            ok_detail=f"{len(package.instructions)} characters.",
            blocking=False,
        )
    )

    task_problems: list[str] = []
    counts: Counter[str] = Counter()
    try:
        tasks = package.oracle_tasks()
        counts = Counter(task.difficulty for task in tasks)
        ids = [task.id for task in tasks]
        task_problems += [f"duplicate task id {task_id!r}" for task_id, n in Counter(ids).items() if n > 1]
        if not tasks:
            task_problems.append("the package ships no oracle tasks (tests/oracle_tasks/*.json); at least one is required")
        if strict:
            for difficulty, minimum in BUILTIN_MIN_TASKS.items():
                if counts[difficulty] < minimum:
                    task_problems.append(f"needs at least {minimum} {difficulty} oracle task(s), found {counts[difficulty]}")
    except GymPackageError as exc:
        task_problems += exc.problems
    checks.append(
        _check(
            "oracle_tasks_present",
            "Oracle tasks are present and well-formed",
            task_problems,
            ok_detail=", ".join(f"{counts[d]} {d}" for d in ("easy", "medium", "hard")) + ".",
            data={"by_difficulty": dict(counts)},
        )
    )
    return checks


async def validate_gym(
    package: GymPackage,
    manager: EnvManager,
    *,
    python_runner: PythonVerifierRunner | None = None,
    strict: bool = False,
    progress: Progress | None = None,
) -> GymValidationReport:
    """Run every validation step. ``strict`` applies the built-in gym requirements of spec §8."""
    started = time.perf_counter()
    notify = progress or (lambda _stage, _message: None)
    report = GymValidationReport(valid=False, gym_id=package.id, version=package.version, package_hash=package.package_hash)
    stats = report.stats
    stats["tools"] = len(package.registry)

    def finish() -> GymValidationReport:
        report.valid = not any(c.blocking and c.status in ("fail", "error", "skip") for c in report.checks)
        report.duration_ms = round((time.perf_counter() - started) * 1000, 3)
        return report

    notify("static", "Checking manifest, schemas and documentation")
    report.checks += static_checks(package, strict=strict)

    # ------------------------------------------------------------------ database
    notify("database", "Building the database from schema and seed")
    try:
        template = manager.rebuild_template(package) if package.trusted else manager.template_path(package)
        problems = integrity_problems(template)
        with sqlite_session(template, read_only=True) as db:
            schema = describe_schema(db, with_counts=True)
        rows = {table.name: int(table.row_count or 0) for table in schema.tables}
        stats["tables"] = rows
        stats["total_rows"] = sum(rows.values())
        if strict and stats["total_rows"] < BUILTIN_MIN_ROWS:
            problems.append(f"only {stats['total_rows']} seeded rows; built-in gyms need hundreds of realistic records")
        report.checks.append(
            _check("database", "Database loads and passes integrity checks", problems, ok_detail=f"{len(rows)} tables, {stats['total_rows']} rows.", data={"tables": rows})
        )
    except (GymPackageError, OSError) as exc:
        problems = exc.problems if isinstance(exc, GymPackageError) else [str(exc)]
        report.checks.append(_check("database", "Database loads and passes integrity checks", problems))
        return finish()

    # ------------------------------------------------------------------ tools callable
    notify("tools", "Loading tool implementations")
    try:
        implementations = package.load_implementations()
        problems = [f"tool {name!r} has no implementation in {package.manifest.runtime.entrypoint}" for name in package.registry.names() if name not in implementations]
        for name, function in implementations.items():
            parameters = list(inspect.signature(function).parameters.values())
            if not parameters or parameters[0].name != "ctx":
                problems.append(f"tool {name!r}: the first parameter must be `ctx` (the ToolContext)")
        report.checks.append(_check("tools_callable", "Every tool has a callable implementation", problems, ok_detail=f"{len(implementations)} implementations loaded."))
    except Exception as exc:  # noqa: BLE001 - arbitrary package code
        report.checks.append(_check("tools_callable", "Every tool has a callable implementation", [f"importing the tools failed: {type(exc).__name__}: {exc}"]))
        return finish()

    # ------------------------------------------------------------------ environment boots
    notify("environment", "Resetting an environment instance")
    env = manager.create(package.id, package.version, kind="validation")
    try:
        observation = env.reset(seed=0)
        principal = (observation.data or {}).get("environment", {}).get("principal", {})
        report.checks.append(
            _check("environment", "Environment resets and resolves the acting principal", [], ok_detail=f"Acting as {principal.get('name') or principal.get('user_id')} ({principal.get('role')}).")
        )
    except (EpisodeConfigError, Exception) as exc:  # noqa: BLE001 - init hook is package code
        report.checks.append(_check("environment", "Environment resets and resolves the acting principal", [f"{type(exc).__name__}: {exc}"]))
        return finish()
    finally:
        try:
            env.close()
        finally:
            if env.instance_id:
                manager.delete(env.instance_id)

    # ------------------------------------------------------------------ tool cases
    notify("tool_cases", "Running the gym's tool test cases")
    try:
        results = run_tool_cases(
            package,
            lambda: manager.create(package.id, package.version, kind="validation"),
            cleanup=lambda instance: manager.delete(instance.instance_id) if instance.instance_id else None,
        )
        report.tool_case_results = [
            {"id": r.case_id, "tool": r.tool, "passed": r.passed, "skipped": r.skipped, "reason": r.reason, "problems": r.problems, "duration_ms": r.duration_ms}
            for r in results
        ]
        stats["tool_cases"] = len(results)
        skipped = sum(1 for r in results if r.skipped)
        stats["tool_cases_skipped"] = skipped
        failed = [str(r) for r in results if not r.passed]
        if not results:
            failed = ["tests/tool_cases.json contains no cases"]
        elif skipped == len(results):
            failed = ["every tool case was skipped: the data they look up is not in the default seed database"]
        passed_detail = f"{len(results) - skipped} case(s) passed." + (f" {skipped} skipped (the data they look up is not in this database)." if skipped else "")
        report.checks.append(_check("tool_cases", "Tool unit tests pass", failed, ok_detail=passed_detail))
        report.checks.append(
            _check(
                "tool_case_coverage",
                "Every tool is covered: success, invalid input, permission and state-machine cases",
                coverage_problems(package) if results else [],
                ok_detail="All required case kinds are present.",
                blocking=strict,
            )
        )
    except GymPackageError as exc:
        report.checks.append(_check("tool_cases", "Tool unit tests pass", exc.problems))

    # ------------------------------------------------------------------ tool cases on the other seed databases
    # Every seed database of a gym shares its schema, so the tools must behave on each of them.
    default_seed = package.manifest.database.default_seed().id
    others = [seed for seed in package.manifest.database.seed_databases() if seed.id != default_seed]
    if others and package.tool_cases():
        problems: list[str] = []
        summaries: list[str] = []
        per_seed: dict[str, dict[str, int]] = {}
        for seed in others:
            notify("tool_cases", f"Running the tool test cases on seed database {seed.id}")
            try:
                suite = run_tool_suite(
                    package,
                    lambda: manager.create(package.id, package.version, kind="validation"),
                    seed_id=seed.id,
                    initial_state=InitialStateRef(type="seed_database", seed_id=seed.id),
                    cleanup=lambda instance: manager.delete(instance.instance_id) if instance.instance_id else None,
                )
            except (GymPackageError, EpisodeConfigError) as exc:
                problems.append(f"{seed.id}: the database could not be built: {exc}")
                continue
            per_seed[seed.id] = {"passed": suite.passed, "failed": suite.failed, "skipped": suite.skipped}
            summaries.append(f"{seed.id}: {suite.passed} passed" + (f", {suite.skipped} skipped" if suite.skipped else ""))
            problems += [f"{seed.id}: {result}" for result in suite.results if not result.passed]
        stats["tool_cases_other_seeds"] = per_seed
        report.checks.append(
            _check(
                "tool_cases_other_seeds",
                "Tool unit tests pass on every other seed database",
                problems,
                ok_detail="; ".join(summaries) + ".",
                blocking=strict,
                data={"seeds": per_seed},
            )
        )

    # ------------------------------------------------------------------ oracle tasks
    try:
        tasks = package.oracle_tasks()
    except GymPackageError:
        tasks = []  # already reported by the static check
    failures: list[str] = []
    for index, task in enumerate(tasks, start=1):
        notify("oracle_tasks", f"Validating oracle task {index}/{len(tasks)}: {task.name}")
        task_report = await validate_task(task, manager, python_runner=python_runner)
        report.task_reports[task.id or task.name] = task_report
        if not task_report.valid:
            reasons = "; ".join(f"{c.id}: {c.detail}" for c in task_report.checks if c.blocking and c.status in ("fail", "error"))
            failures.append(f"{task.id}: {reasons}")
    stats["oracle_tasks"] = len(tasks)
    if tasks:
        report.checks.append(_check("oracle_tasks", "Oracle validation passes for every task", failures, ok_detail=f"{len(tasks)} task(s) validated."))
    return finish()
