"""Tool tests on demand: run a gym's tool test cases against any of its seed databases (spec §8).

Every gym ships ``tests/tool_cases.json`` - for each tool, calls with the result that must come back
and the database state that must (or must not) change. This module runs those cases against one seed
database, or all of them, and keeps the last report per database so the UI can show "last tested".

Each case runs on a private, freshly reset copy of the database, so nothing here can change a seed
database or a running episode. Tools of uploaded gyms execute inside the sandbox, as always.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from rlgym_core import InitialStateRef, to_iso, utcnow
from rlgym_envruntime import GymPackage, SeedSource
from rlgym_envruntime.testing import run_tool_suite
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db_mgmt import seeds as seed_service
from ..errors import Conflict, Invalid
from ..models import User
from .service import explorable_package
from .upload import require_sandbox

REPORTS_DIR = "tool_tests"


def _report_file(platform: PlatformContext, package: GymPackage, seed_id: str) -> Path:
    return platform.settings.data_dir / REPORTS_DIR / package.id / f"{package.version}-{package.package_hash[:16]}" / f"{seed_id}.json"


def _save(platform: PlatformContext, package: GymPackage, report: dict[str, Any]) -> None:
    path = _report_file(platform, package, report["seed_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, default=str), encoding="utf-8")
    tmp.replace(path)


def _load(platform: PlatformContext, package: GymPackage, seed_id: str) -> dict[str, Any] | None:
    try:
        return json.loads(_report_file(platform, package, seed_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _summary(report: dict[str, Any]) -> dict[str, Any]:
    return {key: report.get(key) for key in ("seed_id", "seed_name", "ok", "error", "totals", "duration_ms", "ran_at", "ran_by", "filtered")}


def case_overview(package: GymPackage) -> dict[str, Any]:
    """How many test cases every tool has (nothing is run)."""
    counts: dict[str, int] = {}
    for case in package.tool_cases():
        counts[str(case.get("tool"))] = counts.get(str(case.get("tool")), 0) + 1
    tools = [{"tool": name, "cases": counts.get(name, 0)} for name in sorted(package.registry.names())]
    return {"cases": sum(counts.values()), "tools": tools, "untested_tools": [entry["tool"] for entry in tools if not entry["cases"]]}


async def overview(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None) -> dict[str, Any]:
    """Test cases per tool plus the last report of every seed database."""
    package = await explorable_package(platform, session, gym_id, version)

    def work() -> dict[str, Any]:
        last = []
        for seed in platform.envs.seeds.list(package):
            report = _load(platform, package, seed.id)
            last.append({"seed_id": seed.id, "seed_name": seed.name, "default": seed.default, "last": _summary(report) if report else None})
        return {**case_overview(package), "seeds": last}

    return {"gym_id": package.id, "version": package.version, **(await asyncio.to_thread(work))}


async def last_report(platform: PlatformContext, session: AsyncSession, gym_id: str, seed_id: str | None = None, version: str | None = None) -> dict[str, Any]:
    """The stored report of the last full or partial run against one seed database."""
    package = await explorable_package(platform, session, gym_id, version)
    seed = seed_service.get_seed(platform, package, seed_id)
    report = await asyncio.to_thread(_load, platform, package, seed.id)
    return {"gym_id": package.id, "version": package.version, "seed_id": seed.id, "report": report}


def _run_one(
    platform: PlatformContext, package: GymPackage, seed: SeedSource, tools: set[str] | None, only: set[str] | None, principal: Any = None
) -> dict[str, Any]:
    """Run the cases against one seed database. Blocking."""
    try:
        seed_service.template_path(platform, package, seed)
    except Conflict as exc:
        problems = (exc.details or {}).get("problems") or []
        return {
            "gym_id": package.id, "gym_version": package.version, "seed_id": seed.id, "ok": False,
            "error": exc.message + (": " + "; ".join(problems[:3]) if problems else ""),
            "totals": {"cases": 0, "passed": 0, "failed": 0, "skipped": 0, "tools": 0, "tools_passed": 0, "tools_failed": 0, "tools_untested": 0},
            "tools": [], "cases": [], "duration_ms": 0.0,
        }

    def cleanup(env: Any) -> None:
        if env.instance_id:
            platform.envs.delete(env.instance_id)

    report = run_tool_suite(
        package,
        lambda: platform.envs.create(package.id, package.version, kind="validation", label=f"tool tests · {seed.id}"),
        seed_id=seed.id,
        initial_state=InitialStateRef(type="seed_database", seed_id=seed.id),
        cleanup=cleanup,
        tools=tools,
        only=only,
        principal=principal,
    )
    return report.to_dict()


async def run(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User | None,
    gym_id: str,
    version: str | None = None,
    *,
    seed_id: str | None = None,
    all_seeds: bool = False,
    tools: list[str] | None = None,
    case_ids: list[str] | None = None,
    principal: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the gym's tool test cases against one seed database (default: the gym's default) or all of them.

    ``tools`` / ``case_ids`` narrow the run. ``principal`` runs the cases as another user or with other
    context values than the database's default (for one database only). Returns one report per
    database, each with totals, a per-tool summary and every case with the problems found.
    """
    from . import context as context_service

    chosen_principal = context_service._principal(principal)
    if chosen_principal is not None and all_seeds:
        raise Invalid("A context belongs to one database: choose the database, not all of them.", details={"field": "principal"})
    package = await explorable_package(platform, session, gym_id, version)
    if not package.trusted:
        require_sandbox(platform)
    unknown = sorted(set(tools or []) - set(package.registry.names()))
    if unknown:
        raise Invalid(f"Unknown tool(s) for gym {package.id!r}: {', '.join(unknown)}.", details={"field": "tools", "unknown": unknown})
    if not package.tool_cases():
        raise Conflict(f"Gym {package.ref} has no tool test cases (tests/tool_cases.json).")
    known_cases = {str(case.get("id")) for case in package.tool_cases()}
    missing = sorted(set(case_ids or []) - known_cases)
    if missing:
        raise Invalid(f"Unknown test case(s): {', '.join(missing[:10])}.", details={"field": "case_ids", "unknown": missing[:50]})
    chosen = platform.envs.seeds.list(package) if all_seeds else [seed_service.get_seed(platform, package, seed_id)]

    locks: dict[str, asyncio.Lock] = platform.extras.setdefault("tool_test_locks", {})
    lock = locks.setdefault(f"{package.id}@{package.version}", asyncio.Lock())
    if lock.locked():
        raise Conflict(f"Tool tests are already running for {package.ref}. Wait for them to finish.")
    if chosen_principal is not None:
        checked = await context_service.preview(platform, session, gym_id, version=version, seed_id=chosen[0].id, principal=principal)
        if not checked["ok"]:
            raise Invalid(checked["error"], details={"field": "principal"})
    # A run under another context is, like a narrowed run, not "the last full test" of the database.
    filtered = bool(tools or case_ids or chosen_principal)
    stamp = {"ran_at": to_iso(utcnow()), "ran_by": actor.email if actor else None, "filtered": filtered}
    if chosen_principal is not None:
        stamp["context"] = chosen_principal.model_dump(mode="json", exclude={"fallback_query"})
    reports: list[dict[str, Any]] = []
    async with lock:
        for seed in chosen:
            report = await asyncio.to_thread(_run_one, platform, package, seed, set(tools) if tools else None, set(case_ids) if case_ids else None, chosen_principal)
            report.update(seed_name=seed.name, **stamp)
            if not filtered:
                # Only a full run replaces the stored report: "last tested" always means every case.
                await asyncio.to_thread(_save, platform, package, report)
            reports.append(report)

    totals = {key: sum(report["totals"].get(key, 0) for report in reports) for key in ("cases", "passed", "failed", "skipped")}
    return {
        "gym_id": package.id,
        "version": package.version,
        "ok": all(report["ok"] for report in reports),
        "totals": {**totals, "databases": len(reports), "databases_passed": sum(1 for report in reports if report["ok"])},
        "reports": reports,
        **stamp,
    }
