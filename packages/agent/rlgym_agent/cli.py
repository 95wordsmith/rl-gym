"""``gymctl`` — command-line tools for gym authors (spec §20).

    gymctl validate <path> [--strict] [--json] [--sandbox]
    gymctl pack <path> [-o out.zip]
    gymctl import-mcp <source-folder> <gym-folder> [--config import.json] [--no-test]
    gymctl test-tools <gym-folder> [--seed ID | --all-seeds] [--tool NAME ...] [--json] [-v]
    gymctl reset-db <gym-folder> [--seed ID] [--data-dir DIR]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import tempfile
from pathlib import Path
from typing import Any

from rlgym_core import GymValidationReport, ValidationCheck
from rlgym_envruntime import EnvManager, GymPackage, GymPackageError, GymRegistry

from .gymcheck import validate_gym

_MARK = {"pass": "PASS", "fail": "FAIL", "error": "ERROR", "warn": "WARN", "skip": "SKIP"}


def _failed_load(problems: list[str]) -> GymValidationReport:
    return GymValidationReport(
        valid=False,
        checks=[ValidationCheck(id="manifest", label="Manifest and file layout are valid", status="fail", detail="; ".join(problems), data={"problems": problems})],
    )


def validate_path(path: Path, *, strict: bool = False, sandbox: bool = False, quiet: bool = False) -> GymValidationReport:
    """Validate the gym package at ``path`` in a throwaway data directory."""
    if sandbox:
        try:
            from rlgym_sandbox_runner import validate_package_in_sandbox
        except ImportError as exc:  # pragma: no cover - the runner ships with the platform
            raise SystemExit(f"--sandbox needs the sandbox runner package: {exc}") from exc
        return validate_package_in_sandbox(path, strict=strict)
    try:
        # A contributor validating their own working copy trusts it; uploads always use the sandbox.
        package = GymPackage.load(path, trusted=True)
    except GymPackageError as exc:
        return _failed_load(exc.problems)
    with tempfile.TemporaryDirectory(prefix="gymctl-", ignore_cleanup_errors=True) as data_dir:
        registry = GymRegistry(None, None)
        registry.add(package)
        manager = EnvManager(data_dir, registry)

        def progress(_stage: str, message: str) -> None:
            if not quiet:
                print(f"  … {message}", file=sys.stderr, flush=True)

        return asyncio.run(validate_gym(package, manager, strict=strict, progress=progress))


def print_report(report: GymValidationReport) -> None:
    title = f"{report.gym_id}@{report.version}" if report.gym_id else "gym package"
    print(f"\nValidation of {title}")
    for check in report.checks:
        print(f"  [{_MARK.get(check.status, check.status):5s}] {check.label}")
        if check.status != "pass" or not check.detail:
            problems = (check.data or {}).get("problems") or ([check.detail] if check.detail else [])
            for problem in problems[:25]:
                print(f"          - {problem}")
        else:
            print(f"          {check.detail}")
    for task_id, task_report in report.task_reports.items():
        warnings = [c for c in task_report.checks if c.status == "warn"]
        for check in warnings:
            print(f"  [WARN ] {task_id}: {check.detail}")
    stats = report.stats
    if stats:
        print(
            f"\n  {stats.get('tools', 0)} tools · {stats.get('total_rows', 0)} seeded rows · "
            f"{stats.get('tool_cases', 0)} tool cases · {stats.get('oracle_tasks', 0)} oracle tasks · {report.duration_ms / 1000:.1f}s"
        )
    print(f"\n{'VALID' if report.valid else 'INVALID'}: {title}\n")


def _cmd_validate(args: argparse.Namespace) -> int:
    report = validate_path(Path(args.path), strict=args.strict, sandbox=args.sandbox, quiet=args.json)
    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        print_report(report)
    return 0 if report.valid else 1


def _cmd_pack(args: argparse.Namespace) -> int:
    try:
        package = GymPackage.load(Path(args.path), trusted=False)
    except GymPackageError as exc:
        print("Cannot pack an invalid package:\n  - " + "\n  - ".join(exc.problems), file=sys.stderr)
        return 1
    out = Path(args.output or f"{package.id}-{package.version}.zip")
    out.write_bytes(package.to_zip_bytes())
    print(f"wrote {out} ({out.stat().st_size} bytes, package hash {package.package_hash[:16]}…)")
    return 0


def _cmd_import(args: argparse.Namespace) -> int:
    from .importer.build import ImportProblem, import_gym

    try:
        result = import_gym(Path(args.source), Path(args.dest), config_path=Path(args.config) if args.config else None, self_test=not args.no_test)
    except ImportProblem as exc:
        print(f"Import failed: {exc}", file=sys.stderr)
        return 2
    print(result.summary())
    print(f"\nDetails: {Path(args.dest) / 'IMPORT_REPORT.md'}")
    return 0 if result.ok else 1


def resolve_gym_path(text: str) -> Path:
    """A gym folder given as a path, or the id of a built-in gym (``packages/gyms/<id>``)."""
    path = Path(text)
    if (path / "gym.json").is_file():
        return path
    # <repo>/packages/agent/rlgym_agent/cli.py -> <repo>/packages/gyms/<id>
    builtin = Path(__file__).resolve().parents[2] / "gyms" / text
    if (builtin / "gym.json").is_file():
        return builtin
    raise SystemExit(f"{text!r} is neither a gym folder (no gym.json) nor the id of a built-in gym (packages/gyms/<id>)")


def test_tools(path: Path, *, seeds: list[str] | None = None, tools: set[str] | None = None, progress: Any = None) -> list[Any]:
    """Run a gym's tool cases against one or more of its seed databases (``None`` = the default one)."""
    from rlgym_core import InitialStateRef
    from rlgym_envruntime.testing import run_tool_suite

    package = GymPackage.load(path, trusted=True)
    reports = []
    with tempfile.TemporaryDirectory(prefix="gymctl-", ignore_cleanup_errors=True) as data_dir:
        registry = GymRegistry(None, None)
        registry.add(package)
        manager = EnvManager(data_dir, registry)
        for seed_id in seeds or [manager.seeds.default_id(package)]:
            reports.append(
                run_tool_suite(
                    package,
                    lambda: manager.create(package.id, package.version, kind="validation"),
                    seed_id=seed_id,
                    initial_state=InitialStateRef(type="seed_database", seed_id=seed_id),
                    tools=tools,
                    cleanup=lambda instance: manager.delete(instance.instance_id) if instance.instance_id else None,
                    progress=progress,
                )
            )
    return reports


def _cmd_test_tools(args: argparse.Namespace) -> int:
    import json

    path = resolve_gym_path(args.gym)
    try:
        package = GymPackage.load(path, trusted=True)
    except GymPackageError as exc:
        print("Invalid package:\n  - " + "\n  - ".join(exc.problems), file=sys.stderr)
        return 2
    known = [seed.id for seed in package.manifest.database.seed_databases()]
    seeds = known if args.all_seeds else ([args.seed] if args.seed else None)
    if args.seed and args.seed not in known:
        print(f"unknown seed database {args.seed!r}; this gym has: {', '.join(known)}", file=sys.stderr)
        return 2
    unknown = sorted(set(args.tool or []) - set(package.registry.names()))
    if unknown:
        print(f"unknown tool(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    def progress(index: int, total: int, result: Any) -> None:
        if args.verbose and not args.json:
            print(f"  [{index}/{total}] {result}", flush=True)

    try:
        reports = test_tools(path, seeds=seeds, tools=set(args.tool) if args.tool else None, progress=progress)
    except GymPackageError as exc:
        print("Could not build the database:\n  - " + "\n  - ".join(exc.problems), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps([report.to_dict() for report in reports], indent=2, default=str))
    else:
        for report in reports:
            totals = report.to_dict(cases=False)["totals"]
            print(f"\n{package.ref} on database {report.seed_id}: {totals['passed']} passed, {totals['failed']} failed, {totals['skipped']} skipped "
                  f"— {totals['tools_passed']}/{totals['tools']} tools pass ({report.duration_ms / 1000:.1f}s)")
            for result in report.results:
                if not result.passed:
                    print(f"  FAILED  {result.case_id}: " + "; ".join(result.problems)[:700])
            if args.verbose:
                for result in report.results:
                    if result.skipped:
                        print(f"  skipped {result.case_id}: {result.reason[:200]}")
    return 0 if all(report.ok for report in reports) else 1


def _cmd_reset_db(args: argparse.Namespace) -> int:
    """Rebuild template databases from their seed (standalone: for a data directory you name)."""
    path = resolve_gym_path(args.gym)
    package = GymPackage.load(path, trusted=True)
    data_dir = Path(args.data_dir) if args.data_dir else Path(tempfile.mkdtemp(prefix="gymctl-data-"))
    registry = GymRegistry(None, None)
    registry.add(package)
    manager = EnvManager(data_dir, registry)
    try:
        built = {args.seed: manager.rebuild_template(package, args.seed)} if args.seed else manager.rebuild_all_templates(package)
    except (GymPackageError, KeyError) as exc:
        print(f"Reset failed: {exc}", file=sys.stderr)
        return 1
    for seed_id, template in built.items():
        print(f"rebuilt {seed_id}: {template}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gymctl", description="Validate, import, test and package gym environments.")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="Run every validation check on a gym package directory")
    validate.add_argument("path")
    validate.add_argument("--strict", action="store_true", help="apply the built-in gym requirements (task mix, coverage, data volume)")
    validate.add_argument("--json", action="store_true", help="print the report as JSON")
    validate.add_argument("--sandbox", action="store_true", help="run the package's code inside the Docker sandbox instead of this process")
    validate.set_defaults(func=_cmd_validate)

    pack = sub.add_parser("pack", help="Create an uploadable ZIP of a gym package")
    pack.add_argument("path")
    pack.add_argument("-o", "--output")
    pack.set_defaults(func=_cmd_pack)

    importer = sub.add_parser("import-mcp", help="Build a gym package from MCP tool definitions + seed SQL files")
    importer.add_argument("source", help="folder with the tool JSON and the seed .sql files (never modified)")
    importer.add_argument("dest", help="gym package folder to create or refresh (its import.json holds your settings)")
    importer.add_argument("--config", help="use this settings file instead of <dest>/import.json")
    importer.add_argument("--no-test", action="store_true", help="do not run the generated tool tests")
    importer.set_defaults(func=_cmd_import)

    tests = sub.add_parser("test-tools", help="Run a gym's tools against its database(s) using its tool test cases")
    tests.add_argument("gym", help="gym folder, or the id of a built-in gym")
    tests.add_argument("--seed", help="test against this seed database (default: the gym's default one)")
    tests.add_argument("--all-seeds", action="store_true", help="test against every seed database of the gym")
    tests.add_argument("--tool", action="append", help="only test this tool (repeatable)")
    tests.add_argument("--json", action="store_true", help="print the full report as JSON")
    tests.add_argument("-v", "--verbose", action="store_true", help="print every case as it runs")
    tests.set_defaults(func=_cmd_test_tools)

    reset = sub.add_parser("reset-db", help="Rebuild a gym's template database(s) from the seed files")
    reset.add_argument("gym", help="gym folder, or the id of a built-in gym")
    reset.add_argument("--seed", help="only this seed database (default: all of them)")
    reset.add_argument("--data-dir", help="platform data directory holding the templates (default: a temporary one)")
    reset.set_defaults(func=_cmd_reset_db)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
