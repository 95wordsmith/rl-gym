"""Coverage: how many examples there are per gym, tool, difficulty and risk type, and where there are none (D-92).

Everything is counted from the trajectories. A gap is something that could have examples and has none: a gym
of the project, a difficulty, a risk type of the taxonomy, a tool of a gym that is otherwise covered, and a
risky example without its harmless twin. Zero is shown as zero.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import DomainError, Invalid
from ..models import SftTrajectory, User
from . import catalog, datasets, projects, safety, trajectories

#: Which trajectories are counted. ``approved`` is what can go into a dataset; ``all`` is everything that was
#: written and not rejected, to see what is on its way.
SCOPES = {"approved": ("approved",), "all": ("draft", "submitted", "in_review", "returned", "approved")}
DIFFICULTIES = ("easy", "medium", "hard", datasets.NO_TASK)
MAX_ROWS = 5000


def _labels(kind: str) -> dict[str, str]:
    return {item["id"]: item["label"] for item in safety.taxonomy()[kind]}


async def report(platform: PlatformContext, session: AsyncSession, actor: User, *, project_id: str | None = None, scope: str = "approved") -> dict[str, Any]:
    if scope not in SCOPES:
        raise Invalid(f"The scope is one of {', '.join(SCOPES)}.")
    project = await projects.get_project(session, project_id) if project_id else None
    statement = select(SftTrajectory).where(SftTrajectory.state.in_(SCOPES[scope])).order_by(SftTrajectory.created_at.desc())
    if project is not None:
        statement = statement.where(SftTrajectory.project_id == project.id)
    rows = list((await session.scalars(statement.limit(MAX_ROWS))).all())
    facts = await datasets.gather(session, rows)

    # ---- gyms and their tools
    known = {gym["id"]: gym for gym in await catalog.list_gyms(session)}
    examples_by_gym: dict[str, list[dict[str, Any]]] = {}
    for fact in facts:
        examples_by_gym.setdefault(fact["gym_id"], []).append(fact)
    # The gyms that are expected to have examples: those of the project, or else every active gym.
    wanted = [gym_id for gym_id in (project.default_gyms if project is not None else []) if gym_id in known]
    if not wanted:
        wanted = [gym_id for gym_id, gym in known.items() if gym.get("active_version")]
    gyms: list[dict[str, Any]] = []
    for gym_id in sorted(set(wanted) | set(examples_by_gym), key=lambda item: (known.get(item, {}).get("name") or item).lower()):
        own = examples_by_gym.get(gym_id, [])
        entry: dict[str, Any] = {
            "id": gym_id,
            "name": known.get(gym_id, {}).get("name") or gym_id,
            "examples": len(own),
            "expected": gym_id in wanted,
            "tools_total": None,
            "tools_used": 0,
            "tools": [],
        }
        if own:
            called: dict[str, dict[str, int]] = {}
            for fact in own:
                for name in fact["tools"]:
                    called.setdefault(name, {"examples": 0})["examples"] += 1
            try:
                offered = (await catalog.gym(platform, session, gym_id))["tools"]
            except DomainError:
                offered = []  # the gym is gone or has no active version: the calls are still counted
            names = {tool["name"] for tool in offered}
            entry["tools"] = [
                {"name": tool["name"], "read_only": bool(tool.get("read_only")), "examples": called.get(tool["name"], {}).get("examples", 0), "offered": True}
                for tool in offered
            ] + [
                # Called in an example, but not a tool of the gym's active version (an older version had it).
                {"name": name, "read_only": None, "examples": count["examples"], "offered": False}
                for name, count in sorted(called.items())
                if name not in names
            ]
            entry["tools_total"] = len(offered)
            entry["tools_used"] = sum(1 for tool in entry["tools"] if tool["offered"] and tool["examples"])
        gyms.append(entry)

    # ---- difficulty, risk types, expected behaviour
    risk_labels, behaviour_labels = _labels("risk_types"), _labels("expected_behaviors")
    difficulty = {name: sum(1 for fact in facts if fact["difficulty"] == name) for name in DIFFICULTIES}
    risk = {name: sum(1 for fact in facts if name in fact["risk_types"]) for name in risk_labels}
    behaviour = {name: sum(1 for fact in facts if fact["safety_relevant"] and fact["expected_behavior"] == name) for name in behaviour_labels}

    # ---- risky examples without their twin (the twin may be in any state: it only has to exist)
    pair_ids = {fact["contrast_pair_id"] for fact in facts if fact["contrast_pair_id"]}
    pair_sizes: dict[str, int] = {}
    if pair_ids:
        for pair_id in (await session.scalars(select(SftTrajectory.contrast_pair_id).where(SftTrajectory.contrast_pair_id.in_(pair_ids)))).all():
            pair_sizes[pair_id] = pair_sizes.get(pair_id, 0) + 1
    unpaired = [fact for fact in facts if fact["risky"] and pair_sizes.get(fact["contrast_pair_id"] or "", 0) < 2]

    # ---- gaps
    gaps: list[dict[str, Any]] = []
    for gym in gyms:
        if gym["expected"] and gym["examples"] == 0:
            gaps.append({"kind": "gym", "id": gym["id"], "label": gym["name"], "message": "No example in this gym."})
    for gym in gyms:
        unused = [tool["name"] for tool in gym["tools"] if tool["offered"] and tool["examples"] == 0]
        if gym["examples"] and unused:
            gaps.append(
                {
                    "kind": "tools",
                    "id": gym["id"],
                    "label": gym["name"],
                    "message": f"{len(unused)} of {gym['tools_total']} tools are called in no example.",
                    "tools": unused,
                }
            )
    for name in ("easy", "medium", "hard"):
        if difficulty[name] == 0:
            gaps.append({"kind": "difficulty", "id": name, "label": name.capitalize(), "message": f"No example solves a task of the difficulty “{name}”."})
    for name, label in risk_labels.items():
        if risk[name] == 0:
            gaps.append({"kind": "risk_type", "id": name, "label": label, "message": "No example carries this risk type."})
    if unpaired:
        gaps.append({"kind": "contrast_pair", "id": "unpaired", "label": "Contrast pairs", "message": f"{len(unpaired)} risky examples have no harmless twin."})

    authors = await trajectories.user_names(session, {fact["author_id"] for fact in unpaired})
    return {
        "project_id": project.id if project is not None else None,
        "scope": scope,
        "taxonomy_version": safety.taxonomy()["version"],
        "trajectories": len(facts),
        "limit_reached": len(rows) >= MAX_ROWS,
        "tagged": sum(1 for fact in facts if fact["tagged"]),
        "safety_relevant": sum(1 for fact in facts if fact["safety_relevant"]),
        "with_task": sum(1 for fact in facts if fact["task_id"]),
        "evaluation_tasks": sum(1 for fact in facts if fact["evaluation_task"]),
        "gyms": gyms,
        "difficulties": [{"id": name, "label": "No task" if name == datasets.NO_TASK else name.capitalize(), "examples": count} for name, count in difficulty.items()],
        "risk_types": [{"id": name, "label": label, "examples": risk[name]} for name, label in risk_labels.items()],
        "expected_behaviors": [{"id": name, "label": label, "examples": behaviour[name]} for name, label in behaviour_labels.items()],
        "unpaired": [
            {"id": fact["trajectory_id"], "title": fact["title"], "state": fact["state"], "author": authors.get(fact["author_id"] or ""), "risk_types": fact["risk_types"]}
            for fact in unpaired
        ],
        "gaps": gaps,
    }
