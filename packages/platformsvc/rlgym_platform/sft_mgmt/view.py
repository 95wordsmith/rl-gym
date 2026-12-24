"""What the author of a training conversation receives: what a model would see, and nothing else.

Everything the pages show about a trajectory is built here, so there is one place that decides what leaves
the server. It holds the instructions, the tool definitions, the turns and the settings the author chose.
It does not hold the id of the database copy, the state of the database, what a call changed, or how the
task is checked. Looking at those is a request of its own (``trajectories.reveal``), and it is recorded.
"""

from __future__ import annotations

from typing import Any

from rlgym_agent import conversation_system_message
from rlgym_envruntime import Environment

from ..models import SftProject, SftTrajectory, User
from . import permissions

EDITABLE_STATES = ("draft", "returned")


def may_work_on(row: SftTrajectory, actor: User) -> bool:
    return permissions.allows(actor.role, permissions.WRITE) and (row.author_id == actor.id or actor.role == "admin")


def may_edit(row: SftTrajectory, actor: User) -> bool:
    return row.state in EDITABLE_STATES and may_work_on(row, actor)


def context(env: Environment, system_message: str) -> dict[str, Any]:
    """The instructions and the tools exactly as a model call would carry them."""
    read_only = {tool.name: tool.read_only for tool in env.executor.exposed_tools()}
    tools = [{**spec.model_dump(mode="json"), "read_only": read_only.get(spec.name, True)} for spec in env.tool_specs()]
    return {"system_message": conversation_system_message(env, system_message), "tools": tools}


def counts(turns: list[dict[str, Any]]) -> dict[str, int]:
    results = [turn for turn in turns if turn.get("role") == "tool"]
    return {
        "turns": len(turns),
        "user_turns": sum(1 for turn in turns if turn.get("role") == "user"),
        "assistant_turns": sum(1 for turn in turns if turn.get("role") == "assistant"),
        "tool_calls": len(results),
        "failed_calls": sum(1 for turn in results if not (turn.get("result") or {}).get("ok")),
        "to_recheck": sum(1 for turn in results if turn.get("changed_by_replay")),
    }


def authorship(turns: list[dict[str, Any]]) -> str:
    """``human`` only when every text and every thinking was written by a person (the same rule as ``export.authorship``)."""
    by_model = any(
        turn.get("origin", "human") != "human" or turn.get("thinking_origin") not in (None, "human") for turn in turns if turn.get("role") != "tool"
    )
    return "model_assisted" if by_model else "human"


def safety_summary(safety: dict[str, Any] | None) -> dict[str, Any] | None:
    """The safety tags of a trajectory as the pages show them. ``None`` while nobody has tagged it."""
    safety = safety or {}
    if "safety_relevant" not in safety:
        return None
    return {
        "safety_relevant": bool(safety["safety_relevant"]),
        "risk_types": list(safety.get("risk_types") or []),
        "expected_behavior": safety.get("expected_behavior"),
        "severity": safety.get("severity"),
        "safety_notes": safety.get("safety_notes") or "",
        "taxonomy_version": safety.get("taxonomy_version"),
    }


def summary(row: SftTrajectory, actor: User, *, project_name: str | None = None, author: str | None = None) -> dict[str, Any]:
    return {
        "id": row.id,
        "project_id": row.project_id,
        "project_name": project_name,
        "title": row.title,
        "state": row.state,
        "task_id": row.task_id,
        "gym_id": row.gym_id,
        "gym_version": row.gym_version,
        "gym_name": (row.environment or {}).get("gym_name"),
        "author_id": row.author_id,
        "author": author,
        "mine": row.author_id == actor.id,
        "can_edit": may_edit(row, actor),
        "can_withdraw": row.state == "submitted" and may_work_on(row, actor),
        "version": row.version,
        "submitted_at": row.submitted_at,
        "thinking_mode": row.thinking_mode,
        "revision": row.revision,
        "counts": counts(row.turns or []),
        "looked_behind": bool(row.revealed),
        "safety": safety_summary(row.safety),
        #: ``model_assisted`` as soon as one text or thinking began as a model's draft.
        "authorship": authorship(row.turns or []),
        "contrast_pair_id": row.contrast_pair_id,
        "active_seconds": row.active_seconds,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def author_view(
    row: SftTrajectory,
    project: SftProject,
    actor: User,
    *,
    author: str | None = None,
    task: dict[str, Any] | None = None,
    shown: dict[str, Any] | None = None,
    pair: dict[str, Any] | None = None,
    review: dict[str, Any] | None = None,
    drafting: dict[str, Any] | None = None,
) -> dict[str, Any]:
    environment = row.environment or {}
    data = summary(row, actor, project_name=project.name, author=author)
    data.update(
        project={
            "id": project.id,
            "name": project.name,
            "guidelines": project.guidelines,
            "thinking_mode": project.thinking_mode,
            "export_format": project.export_format,
            "thinking_field": project.thinking_field,
        },
        task=task,
        settings=row.settings,
        environment={
            "gym_name": environment.get("gym_name"),
            "principal": environment.get("principal"),
            "start_time": environment.get("start_time"),
        },
        turns=row.turns or [],
        composer=row.composer or {},
        revealed=row.revealed or [],
        # The other half of a contrast pair, and whether this conversation should have one.
        pair=pair,
        # Who reviews it, what was decided, the remarks on its turns, and what the reader may do about it.
        review=review,
        # Whether a model may draft the next turn here, the draft that is open, and which turns began as one.
        drafting=drafting,
        # The last report of the automatic checks, and the reasons written for its warnings when it was handed in.
        checks=row.checks,
        overrides=[
            {"check": item.get("check"), "title": item.get("title"), "reason": item.get("reason"), "findings": item.get("findings"), "version": item.get("version")}
            for item in row.overrides or []
        ],
    )
    if shown is not None:
        data.update(shown)
    return data
