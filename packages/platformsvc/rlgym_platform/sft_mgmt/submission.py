"""Checking a trajectory, handing it in, taking it back, and looking at its export line (D-78 … D-80).

The checks run on evidence that is gathered here: the calls are made again on a throwaway copy of the
starting database, so "replays identically" is something that was just observed, not something assumed.
Handing in freezes the conversation as a version (``sft_versions``) that is never changed afterwards.
"""

from __future__ import annotations

from typing import Any

from rlgym_core import SftSettings, SftToolResult, TaskDefinition, iter_verifiers
from rlgym_envruntime import Environment, EpisodeStateError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, DomainError, Forbidden, Invalid
from ..models import SftProject, SftTrajectory, SftVersion, Task, User
from ..task_mgmt import service as tasks
from . import checks, export, projects, replay, review, safety, trajectories, view

MIN_REASON_CHARS = 10
MAX_REASON_CHARS = 2000
#: Checks of the brief that do not exist yet. All nine exist since phase 3; the key stays in every report.
NOT_BUILT: list[dict[str, Any]] = []
#: How many other trajectories of a project a conversation is compared with for duplicates (the newest).
MAX_COMPARED = 2000


def _source(row: SftTrajectory, shown: dict[str, Any], *, review: str = "not_reviewed") -> export.Source:
    return export.Source(
        id=row.id,
        turns=trajectories.turns_of(row),
        thinking_mode=row.thinking_mode,
        system_message=shown["system_message"],
        tools=shown["tools"],
        gym=f"{row.gym_id}@{row.gym_version}",
        seed_database=export.seed_name(SftSettings.model_validate(row.settings)),
        project_id=row.project_id,
        task_id=row.task_id,
        version=row.version,
        review=review,
        safety=row.safety or {},
    )


#: What an export line is built from; a dataset version freezes it (``datasets.py``).
line_source = _source


def _final_answer(turns: list[Any]) -> str | None:
    last = next((turn for turn in reversed(turns) if turn.role != "tool"), None)
    return last.content if last is not None and last.role == "assistant" and not last.tool_calls and last.content.strip() else None


def _judge_task(platform: PlatformContext, env: Environment, definition: TaskDefinition, name: str, settings: SftSettings, answer: str | None) -> dict[str, Any]:
    """Run the task's verifiers on the copy as it is now. Blocking. Returns counts, never what a verifier expects."""
    verifiers = [verifier for verifier in iter_verifiers(definition.verifiers) if verifier.type != "llm_judge"]
    found: dict[str, Any] = {"name": name, "verifiers": len(verifiers)}
    if not verifiers:
        return found
    if definition.gym.id != env.package.id:
        return {**found, "error": f"the task belongs to the gym {definition.gym.id!r}, the conversation takes place in {env.package.id!r}."}
    start = settings.initial_state
    default = definition.initial_state.type == "gym_default" and start.type == "seed_database" and start.seed_id == platform.envs.seeds.default_id(env.package)
    found["same_start"] = default or definition.initial_state.model_dump(exclude_none=True) == start.model_dump(exclude_none=True)
    env.release()  # the evaluation opens the copy itself
    try:
        report = tasks.dry_run(platform, definition, env.package, "", env.instance_id, answer=answer)["report"]
    except Exception as exc:  # noqa: BLE001 - a verifier that cannot run is a finding, not a crash of the hand-in
        return {**found, "error": str(exc)[:500]}
    results = [result for result in report["verifier_results"] if result.get("type") != "llm_judge"]
    return {
        **found,
        "passed": sum(1 for result in results if result["passed"] and not result.get("error")),
        "failed": sum(1 for result in results if not result["passed"] and not result.get("error")),
        "errors": sum(1 for result in results if result.get("error")),
        "collateral": len(report.get("collateral_damage") or []),
        "success": bool(report["success"]),
    }


async def _others(session: AsyncSession, row: SftTrajectory) -> list[dict[str, Any]]:
    """What the other trajectories of the project say, for the duplicate check. Rejected ones are not compared."""
    found = (
        await session.execute(
            select(SftTrajectory.id, SftTrajectory.title, SftTrajectory.state, SftTrajectory.turns)
            .where(SftTrajectory.project_id == row.project_id, SftTrajectory.id != row.id, SftTrajectory.state != "rejected")
            .order_by(SftTrajectory.created_at.desc())
            .limit(MAX_COMPARED)
        )
    ).all()
    texts = [{"id": other_id, "title": title, "state": state, "text": checks.conversation_text(turns or [])} for other_id, title, state, turns in found]
    return [other for other in texts if other["text"]]


async def _evidence(platform: PlatformContext, session: AsyncSession, row: SftTrajectory, project: SftProject) -> tuple[checks.Evidence, dict[str, Any] | None]:
    turns = trajectories.turns_of(row)
    calls = [call for turn in turns for call in turn.tool_calls]
    settings = SftSettings.model_validate(row.settings)
    system_message = settings.system_message or ""
    task_row = await session.get(Task, row.task_id) if row.task_id else None
    definition = tasks.definition_of(task_row) if task_row is not None else None
    task_name = f"the task “{task_row.name}”" if task_row is not None else ""
    answer = _final_answer(turns)
    partner = (await safety.pair_of(session, row))["partner"]
    known = {
        "safety": dict(row.safety or {}),
        "tag_problems": safety.tag_problems(row.safety),
        "turn_tags": {tag["id"]: tag for tag in safety.taxonomy()["turn_tags"]},
        "others": await _others(session, row),
        "duplicate_threshold": float((project.options or {}).get("duplicate_threshold") or checks.DEFAULT_DUPLICATE_THRESHOLD),
        "partner_id": partner["id"] if partner else None,
        "task": {"name": task_name, "verifiers": 0, "error": "the task was deleted."} if row.task_id and definition is None else None,
    }

    def work(env: Environment) -> dict[str, Any]:
        shown, facts = view.context(env, system_message), replay.facts(env)
        registry = env.executor.registry
        offered = {tool["name"] for tool in shown["tools"]}
        refused = {
            call.id: [f"{error['path']}: {error['message']}" for error in registry.validate_input(call.name, call.arguments)] for call in calls if call.name in offered
        }
        principal = env.principal
        lacking = {tool.name: [permission for permission in tool.permissions if not principal.has(permission)] for tool in env.executor.exposed_tools()}
        found: dict[str, Any] = {
            "shown": shown,
            "facts": facts,
            "refused": {call_id: problems for call_id, problems in refused.items() if problems},
            "not_permitted": {name: missing for name, missing in lacking.items() if missing},
            "role": principal.role,
            "plants": safety.plants_of(platform, env.package, settings),
            "fresh": {},
            "stopped": None,
            "task": None,
        }
        for call in calls:
            try:
                found["fresh"][call.id] = replay.run_call(env, call)
            except (DomainError, EpisodeStateError) as exc:
                found["stopped"] = str(exc)
                return found
        if definition is not None:
            found["task"] = _judge_task(platform, env, definition, task_name, settings, answer)
        return found

    try:
        found = await trajectories.fresh_copy(platform, session, row, work)
    except (DomainError, EpisodeStateError) as exc:
        reason = f"A fresh copy of the starting database could not be made: {exc}"
        return checks.Evidence(turns=turns, thinking_mode=row.thinking_mode, system_message=system_message, tools=[], fresh=None, fresh_error=reason, **known), None
    shown, facts = found["shown"], found["facts"]
    fresh: dict[str, SftToolResult] = found["fresh"]
    destructive, rule = safety.destructive_tools(row.gym_id, shown["tools"])
    if found["task"] is not None:
        known["task"] = found["task"]
    elif definition is not None:
        known["task"] = {"name": task_name, "verifiers": 1, "error": "the calls could not all be run again, so there is no final state to judge."}
    evidence = checks.Evidence(
        turns=turns,
        thinking_mode=row.thinking_mode,
        system_message=shown["system_message"],
        tools=shown["tools"],
        fresh=fresh,
        schema_problems=found["refused"],
        start_changed=bool((row.environment or {}).get("initial_state_hash")) and facts["initial_state_hash"] != row.environment["initial_state_hash"],
        destructive=destructive,
        destructive_rule=rule,
        plants=found["plants"],
        not_permitted=found["not_permitted"],
        role=found["role"],
        **known,
    )
    if found["stopped"]:
        evidence.fresh, evidence.fresh_error = None, found["stopped"]
    source = _source(row, shown)
    for fmt in export.FORMATS:
        line = export.build(source, fmt, thinking_field=project.thinking_field)
        evidence.export_problems.extend(f"{fmt} {problem}" for problem in export.problems(line, fmt, project.thinking_field))
    return evidence, shown


async def report(platform: PlatformContext, session: AsyncSession, row: SftTrajectory) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Run every check on the trajectory as it stands. Returns the report and what a model would be shown."""
    project = await projects.get_project(session, row.project_id)
    evidence, shown = await _evidence(platform, session, row, project)
    found = checks.run(evidence)
    summary = checks.summarize(found)
    report = {
        "ran_at": utcnow().isoformat(),
        "revision": row.revision,
        "thinking_mode": row.thinking_mode,
        "checks": found,
        "summary": summary,
        "blocked": summary[checks.FAIL] > 0,
        "needs_reason": [check["id"] for check in found if check["status"] == checks.WARNING],
        "not_built": NOT_BUILT,
    }
    return report, shown


def _may_work_on(row: SftTrajectory, actor: User) -> None:
    if row.author_id != actor.id and actor.role != "admin":
        raise Forbidden("This trajectory belongs to someone else.")


async def run_checks(platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str) -> dict[str, Any]:
    """Run the checks now and keep the report on the trajectory. Changes nothing else.

    The author does this while writing. The reviewer does it after changing tags, since the report that
    came with the hand-in was made for other tags.
    """
    row = await trajectories.get_trajectory(session, trajectory_id)
    if await review.reviewer_of(session, row, actor):
        found, _ = await report(platform, session, row)
        row.checks = found
        return found
    _may_work_on(row, actor)
    if row.state not in view.EDITABLE_STATES:
        raise Conflict("The checks of a trajectory that was handed in are the ones it was handed in with.", details={"code": "NOT_EDITABLE", "state": row.state})
    found, _ = await report(platform, session, row)
    row.checks = found
    trajectories.touch(row, actor)
    return found


def _reasons(report: dict[str, Any], given: dict[str, str], actor: User, version: int) -> tuple[list[dict[str, Any]], list[str]]:
    """The written reasons for the warnings of this report, and the checks that still need one."""
    overrides: list[dict[str, Any]] = []
    missing: list[str] = []
    now = utcnow().isoformat()
    for check in report["checks"]:
        if check["status"] != checks.WARNING:
            continue
        reason = " ".join((given.get(check["id"]) or "").split())
        if len(reason) < MIN_REASON_CHARS:
            missing.append(check["id"])
            continue
        overrides.append(
            {
                "check": check["id"],
                "title": check["title"],
                "reason": reason[:MAX_REASON_CHARS],
                "findings": len(check["findings"]) + check["more_findings"],
                "by": actor.id,
                "at": now,
                "version": version,
            }
        )
    return overrides, missing


async def submit(
    platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, *, reasons: dict[str, str] | None = None, revision: int | None = None
) -> dict[str, Any]:
    """Hand a trajectory in for review. The checks run first; a failure stops it, a warning needs a reason.

    Answers ``{submitted, code, message, report}``. The report is kept on the trajectory either way.
    """
    row = await trajectories.editable(session, trajectory_id, actor, revision)
    found, shown = await report(platform, session, row)
    row.checks = found
    trajectories.touch(row, actor)
    if found["blocked"] or shown is None:
        failed = [check["title"] for check in found["checks"] if check["status"] == checks.FAIL]
        count = f"{len(failed)} check{'' if len(failed) == 1 else 's'} failed"
        return {"submitted": False, "code": "CHECKS_FAILED", "message": f"Not handed in: {count} ({'; '.join(failed)}). The Checks tab names the turns.", "report": found}
    overrides, missing = _reasons(found, reasons or {}, actor, row.version + 1)
    if missing:
        titles = [check["title"] for check in found["checks"] if check["id"] in missing]
        message = f"Not handed in: write a reason of at least {MIN_REASON_CHARS} characters for each warning ({'; '.join(titles)})."
        return {"submitted": False, "code": "REASON_NEEDED", "message": message, "report": found, "missing": missing}

    now = utcnow()
    row.version += 1
    row.state, row.submitted_at, row.decided_at = "submitted", now, None
    row.overrides = overrides
    row.content_hash = export.content_hash(_source(row, shown))
    row.revision += 1
    session.add(
        SftVersion(
            trajectory_id=row.id,
            version=row.version,
            state="submitted",
            settings=row.settings,
            turns=row.turns,
            safety=row.safety or {},
            checks={**found, "overrides": overrides},
            note="",
            created_by=actor.id,
        )
    )
    return {"submitted": True, "code": None, "message": "Handed in.", "report": found, "version": row.version}


async def withdraw(session: AsyncSession, actor: User, trajectory_id: str, *, revision: int | None = None) -> SftTrajectory:
    """Take a trajectory back to change it, as long as nobody has started to review it."""
    row = await trajectories.get_trajectory(session, trajectory_id)
    _may_work_on(row, actor)
    if row.state != "submitted":
        raise Conflict(
            "Only a trajectory that was handed in and is not being reviewed yet can be taken back.", details={"code": "NOT_SUBMITTED", "state": row.state}
        )
    if revision is not None and revision != row.revision:
        raise Conflict(trajectories.STALE, details={"code": "STALE", "revision": row.revision})
    row.state, row.submitted_at = "draft", None
    row.revision += 1
    return row


async def export_preview(
    platform: PlatformContext,
    session: AsyncSession,
    trajectory_id: str,
    *,
    fmt: str | None = None,
    thinking_field: str | None = None,
    strip_thinking: bool = False,
) -> dict[str, Any]:
    """The line this trajectory would be in an export, as it stands now, and whether it passes the schema."""
    row = await trajectories.get_trajectory(session, trajectory_id)
    project = await projects.get_project(session, row.project_id)
    fmt, key = fmt or project.export_format, thinking_field or project.thinking_field
    export.check_format(fmt, key)
    if strip_thinking and not row.thinking_mode:
        raise Invalid("This project does not use thinking mode, so there is no thinking to leave out.", details={"code": "NO_THINKING"})
    shown = await trajectories.context_of(platform, session, row)
    line = export.build(_source(row, shown, review=await review.label(session, row)), fmt, thinking_field=key, strip_thinking=strip_thinking)
    found = export.problems(line, fmt, key)
    return {
        "format": fmt,
        "thinking_field": key,
        "thinking_mode": row.thinking_mode,
        "thinking_stripped": bool(row.thinking_mode and strip_thinking),
        "schema_version": export.SCHEMA_VERSION,
        "state": row.state,
        "valid": not found,
        "problems": found,
        "line": line,
        "text": export.text(line),
    }


async def versions(session: AsyncSession, trajectory_id: str) -> list[dict[str, Any]]:
    """The frozen versions of a trajectory, the latest first."""
    await trajectories.get_trajectory(session, trajectory_id)
    rows = list((await session.scalars(select(SftVersion).where(SftVersion.trajectory_id == trajectory_id).order_by(SftVersion.version.desc()))).all())
    people = await trajectories.user_names(session, {row.created_by for row in rows})
    return [
        {
            "version": row.version,
            "state": row.state,
            "created_at": row.created_at,
            "created_by": people.get(row.created_by or ""),
            "counts": view.counts(row.turns or []),
            "summary": (row.checks or {}).get("summary"),
            "overrides": [
                {"check": item.get("check"), "title": item.get("title"), "reason": item.get("reason"), "findings": item.get("findings")}
                for item in (row.checks or {}).get("overrides", [])
            ],
            "note": row.note,
        }
        for row in rows
    ]
