"""``gymctl`` — command-line tools for gym authors (spec §20).

    gymctl validate <path> [--strict] [--json] [--sandbox]
    gymctl pack <path> [-o out.zip]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import tempfile
from pathlib import Path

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gymctl", description="Validate and package gym environments.")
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

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
