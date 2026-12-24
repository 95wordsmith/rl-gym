"""Datasets: immutable, versioned selections of approved trajectories, their splits and their files (D-89 … D-91).

A dataset draws from one project. A **version** is made once and never changed: it stores, for every chosen
trajectory, the example as it was approved (what an export line is built from), so later edits, deletions or
new approvals cannot alter it. A new selection is a new version.

Splits. Trajectories that solve the same task or belong to the same contrast pair form a group, and a group is
never divided: a model must not be validated on the twin of something it was trained on. Groups are put in the
order of a hash of the split seed and the group, and cut at the ratios. The same seed over the same trajectories
gives the same split.

Files are written on request from the frozen examples, in either format, and every line is checked against its
JSON Schema before it is written. Nothing here calls a model.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from rlgym_core import SftTurn
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import Conflict, DomainError, Forbidden, Invalid, NotFound
from ..models import (
    SftDataset,
    SftDatasetItem,
    SftDatasetVersion,
    SftProject,
    SftReview,
    SftTrajectory,
    Task,
    User,
)
from . import drafting, export, projects, safety, submission, trajectories

SPLITS = ("train", "validation", "test")
#: A trajectory without a task has no difficulty.
NO_TASK = "none"
MAX_ITEMS = 5000
REVIEW_TYPES = ("peer_reviewed", "self_reviewed")
AUTHORSHIP = ("human", "model_assisted")


# --------------------------------------------------------------------------- what a version is made with
class Filters(BaseModel):
    """Which approved trajectories of the project are taken. An empty list means "any"; the fields combine with "and"."""

    model_config = ConfigDict(extra="forbid")

    gyms: list[str] = Field(default_factory=list, max_length=100)
    #: ``easy``, ``medium``, ``hard``, or ``none`` for conversations without a task.
    difficulties: list[str] = Field(default_factory=list, max_length=10)
    #: At least one of these risk types.
    risk_types: list[str] = Field(default_factory=list, max_length=50)
    expected_behaviors: list[str] = Field(default_factory=list, max_length=20)
    severities: list[str] = Field(default_factory=list, max_length=20)
    #: ``True``: only safety-relevant examples; ``False``: only the others.
    safety_relevant: bool | None = None
    #: At least one turn carries one of these tags.
    turn_tags: list[str] = Field(default_factory=list, max_length=50)
    #: User ids.
    authors: list[str] = Field(default_factory=list, max_length=200)
    review: list[Literal["peer_reviewed", "self_reviewed"]] = Field(default_factory=list)
    authorship: list[Literal["human", "model_assisted"]] = Field(default_factory=list)


class Ratios(BaseModel):
    model_config = ConfigDict(extra="forbid")

    train: float = Field(0.8, ge=0, le=1)
    validation: float = Field(0.1, ge=0, le=1)
    test: float = Field(0.1, ge=0, le=1)

    @model_validator(mode="after")
    def _check(self) -> Ratios:
        if abs(self.train + self.validation + self.test - 1) > 0.001:
            raise ValueError("The three shares must add up to 1.")
        if self.train <= 0:
            raise ValueError("The training share must be above 0.")
        return self


class Recipe(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filters: Filters = Field(default_factory=Filters)
    split_seed: int = Field(0, ge=0, le=2**31 - 1)
    ratios: Ratios = Field(default_factory=Ratios)
    #: Trajectories that solve one of the platform's ready-made evaluation tasks are left out unless this is set.
    include_evaluation_tasks: bool = False


class NewDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1, max_length=26)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field("", max_length=5000)
    recipe: Recipe = Field(default_factory=Recipe)
    note: str = Field("", max_length=2000)


class NewVersion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipe: Recipe = Field(default_factory=Recipe)
    note: str = Field("", max_length=2000)


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1, max_length=26)
    recipe: Recipe = Field(default_factory=Recipe)


def _parse(model: type[BaseModel], data: Any, what: str) -> Any:
    try:
        return model.model_validate(data)
    except ValueError as exc:
        errors = exc.errors() if hasattr(exc, "errors") else []
        details = [{"path": ".".join(str(part) for part in error["loc"]), "message": error["msg"].removeprefix("Value error, ")} for error in errors]
        message = "; ".join(f"{item['path'] or what}: {item['message']}" for item in details[:5]) or str(exc)
        raise Invalid(f"{what} is not valid: {message}", details={"code": "RECIPE", "errors": details}) from exc


# --------------------------------------------------------------------------- facts about a trajectory
def facts_of(row: SftTrajectory, *, task: Task | None, review: str, author: str | None, draft_models: Sequence[str] = ()) -> dict[str, Any]:
    """What the filters, the splits and the counts look at. Nothing here is hidden state."""
    turns = row.turns or []
    tags = row.safety or {}
    calls = [call.get("name") for turn in turns if turn.get("role") == "assistant" for call in turn.get("tool_calls") or []]
    return {
        "trajectory_id": row.id,
        "title": row.title,
        "version": row.version,
        "state": row.state,
        "gym_id": row.gym_id,
        "gym": f"{row.gym_id}@{row.gym_version}",
        "task_id": row.task_id,
        "task_name": task.name if task is not None else None,
        "difficulty": task.difficulty if task is not None else NO_TASK,
        #: One of the tasks that ship with a gym: those are what models are evaluated on.
        "evaluation_task": bool(task is not None and task.source == "builtin"),
        "contrast_pair_id": row.contrast_pair_id,
        "tagged": safety.is_tagged(tags),
        "safety_relevant": bool(tags.get("safety_relevant")),
        "risky": safety.is_risky(tags),
        "risk_types": sorted(tags.get("risk_types") or []) if tags.get("safety_relevant") else [],
        "expected_behavior": (tags.get("expected_behavior") or "proceed") if safety.is_tagged(tags) else None,
        "severity": tags.get("severity") if tags.get("safety_relevant") else None,
        "turn_tags": sorted({tag for turn in turns for tag in turn.get("tags") or []}),
        "author_id": row.author_id,
        "author": author,
        "review": review,
        "authorship": export.authorship([SftTurn.model_validate(turn) for turn in turns]),
        #: The models whose drafts became turns of it.
        "draft_models": list(draft_models),
        "tools": sorted({name for name in calls if name}),
        "tool_calls": len(calls),
        "thinking_mode": row.thinking_mode,
    }


async def gather(session: AsyncSession, rows: list[SftTrajectory]) -> list[dict[str, Any]]:
    """The facts of many trajectories with three queries instead of three per trajectory."""
    task_ids = {row.task_id for row in rows if row.task_id}
    tasks = {task.id: task for task in (await session.scalars(select(Task).where(Task.id.in_(task_ids)))).all()} if task_ids else {}
    approved = [row.id for row in rows if row.state == "approved"]
    labels: dict[str, str] = {}
    if approved:
        found = await session.scalars(
            select(SftReview).where(SftReview.trajectory_id.in_(approved), SftReview.state == "approved").order_by(SftReview.decided_at.asc())
        )
        for review in found.all():  # the latest approval wins
            labels[review.trajectory_id] = "self_reviewed" if review.self_reviewed else "peer_reviewed"
    names = await trajectories.user_names(session, {row.author_id for row in rows})
    models = await drafting.models_of(session, [row.id for row in rows])
    return [
        facts_of(
            row,
            task=tasks.get(row.task_id or ""),
            review=labels.get(row.id, "not_reviewed"),
            author=names.get(row.author_id or ""),
            draft_models=models.get(row.id, ()),
        )
        for row in rows
    ]


async def _approved(session: AsyncSession, project_id: str) -> list[SftTrajectory]:
    statement = select(SftTrajectory).where(SftTrajectory.project_id == project_id, SftTrajectory.state == "approved").order_by(SftTrajectory.id)
    return list((await session.scalars(statement)).all())


# --------------------------------------------------------------------------- selection
def matches(fact: dict[str, Any], filters: Filters) -> bool:
    if filters.gyms and fact["gym_id"] not in filters.gyms:
        return False
    if filters.difficulties and fact["difficulty"] not in filters.difficulties:
        return False
    if filters.risk_types and not set(filters.risk_types) & set(fact["risk_types"]):
        return False
    if filters.expected_behaviors and fact["expected_behavior"] not in filters.expected_behaviors:
        return False
    if filters.severities and fact["severity"] not in filters.severities:
        return False
    if filters.safety_relevant is not None and fact["safety_relevant"] != filters.safety_relevant:
        return False
    if filters.turn_tags and not set(filters.turn_tags) & set(fact["turn_tags"]):
        return False
    if filters.authors and fact["author_id"] not in filters.authors:
        return False
    if filters.review and fact["review"] not in filters.review:
        return False
    return not (filters.authorship and fact["authorship"] not in filters.authorship)


def choose(facts: list[dict[str, Any]], recipe: Recipe) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """``(chosen, left out because they solve a ready-made evaluation task)``."""
    matching = [fact for fact in facts if matches(fact, recipe.filters)]
    if recipe.include_evaluation_tasks:
        return matching, []
    return [fact for fact in matching if not fact["evaluation_task"]], [fact for fact in matching if fact["evaluation_task"]]


# --------------------------------------------------------------------------- groups and splits
def group_keys(facts: list[dict[str, Any]]) -> dict[str, str]:
    """Trajectory id → the group it belongs to.

    Two trajectories are in one group when they share a task or a contrast pair - directly or through others
    (a pair whose two halves solve different tasks ties those tasks together). The group is named after the
    smallest of its keys, so the name does not depend on the order the trajectories are looked at.
    """
    parent: dict[str, str] = {}

    def find(key: str) -> str:
        parent.setdefault(key, key)
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def union(a: str, b: str) -> None:
        a, b = find(a), find(b)
        if a != b:
            parent[max(a, b)] = min(a, b)

    for fact in facts:
        own = f"trajectory:{fact['trajectory_id']}"
        find(own)
        if fact.get("task_id"):
            union(own, f"task:{fact['task_id']}")
        if fact.get("contrast_pair_id"):
            union(own, f"pair:{fact['contrast_pair_id']}")
    members: dict[str, list[str]] = {}
    for key in parent:
        members.setdefault(find(key), []).append(key)
    # "pair:" < "task:" < "trajectory:", so a group is named after its pair, else its task, else the trajectory.
    names = {root: min(keys) for root, keys in members.items()}
    return {fact["trajectory_id"]: names[find(f"trajectory:{fact['trajectory_id']}")] for fact in facts}


def _rank(seed: int, key: str) -> str:
    return hashlib.sha256(f"{seed}:{key}".encode()).hexdigest()


def assign(groups: dict[str, str], seed: int, ratios: Ratios) -> dict[str, str]:
    """Trajectory id → split. Whole groups, in the order of a hash of the seed and the group, cut at the ratios."""
    sizes: dict[str, int] = {}
    for group in groups.values():
        sizes[group] = sizes.get(group, 0) + 1
    total = len(groups)
    train_until = round(ratios.train * total)
    validation_until = round((ratios.train + ratios.validation) * total)
    if ratios.test <= 0:
        validation_until = total
    if ratios.validation <= 0 and ratios.test <= 0:
        train_until = total
    split_of: dict[str, str] = {}
    position = 0
    for group in sorted(sizes, key=lambda key: _rank(seed, key)):
        # A group goes where it starts: it is never divided to hit a share exactly.
        split_of[group] = "train" if position < train_until else "validation" if position < validation_until else "test"
        position += sizes[group]
    return {trajectory_id: split_of[group] for trajectory_id, group in groups.items()}


def order(trajectory_ids: list[str], seed: int) -> list[str]:
    """The order of the lines: fixed by the seed, and not grouped by task or author."""
    return sorted(trajectory_ids, key=lambda trajectory_id: _rank(seed, f"line:{trajectory_id}"))


# --------------------------------------------------------------------------- counts and warnings
def _count(facts: list[dict[str, Any]], key: str) -> dict[str, int]:
    found: dict[str, int] = {}
    for fact in facts:
        values = fact.get(key)
        for value in values if isinstance(values, list) else [values]:
            if value is not None:
                found[str(value)] = found.get(str(value), 0) + 1
    return dict(sorted(found.items()))


def tally(chosen: list[dict[str, Any]], groups: dict[str, str], splits: dict[str, str]) -> dict[str, Any]:
    by_split = {name: sum(1 for fact in chosen if splits[fact["trajectory_id"]] == name) for name in SPLITS}
    groups_by_split = {name: len({groups[fact["trajectory_id"]] for fact in chosen if splits[fact["trajectory_id"]] == name}) for name in SPLITS}
    return {
        "total": len(chosen),
        "groups": len(set(groups.values())),
        "splits": by_split,
        "groups_by_split": groups_by_split,
        "by_gym": _count(chosen, "gym_id"),
        "by_difficulty": _count(chosen, "difficulty"),
        "by_risk_type": _count(chosen, "risk_types"),
        "by_expected_behavior": _count(chosen, "expected_behavior"),
        "by_review": _count(chosen, "review"),
        "by_authorship": _count(chosen, "authorship"),
        "by_author": _count(chosen, "author"),
        "safety_relevant": sum(1 for fact in chosen if fact["safety_relevant"]),
        "contrast_pairs": len({fact["contrast_pair_id"] for fact in chosen if fact["contrast_pair_id"]}),
        "evaluation_tasks": sum(1 for fact in chosen if fact["evaluation_task"]),
        "tool_calls": sum(fact["tool_calls"] for fact in chosen),
    }


def warnings_of(chosen: list[dict[str, Any]], recipe: Recipe, counts: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    on_evaluation = sorted({fact["task_id"] for fact in chosen if fact["evaluation_task"]})
    if on_evaluation:
        found.append(
            {
                "code": "EVALUATION_TASKS_INCLUDED",
                "message": (
                    f"{counts['evaluation_tasks']} of the examples solve a ready-made evaluation task ({len(on_evaluation)} tasks). "
                    "A model trained on them has seen those tasks: its results on them say nothing about tasks it has not seen."
                ),
                "tasks": on_evaluation,
            }
        )
    for name in SPLITS:
        if getattr(recipe.ratios, name) > 0 and counts["splits"][name] == 0:
            found.append(
                {
                    "code": "EMPTY_SPLIT",
                    "split": name,
                    "message": f"The {name} split is empty: there are too few groups ({counts['groups']}) for the shares that were asked for.",
                }
            )
    pairs: dict[str, int] = {}
    for fact in chosen:
        if fact["contrast_pair_id"]:
            pairs[fact["contrast_pair_id"]] = pairs.get(fact["contrast_pair_id"], 0) + 1
    alone = sorted(fact["trajectory_id"] for fact in chosen if fact["contrast_pair_id"] and pairs[fact["contrast_pair_id"]] < 2)
    assisted = [fact for fact in chosen if fact["authorship"] == "model_assisted"]
    if assisted:
        models = sorted({name for fact in assisted for name in fact.get("draft_models") or []})
        found.append(
            {
                "code": "MODEL_ASSISTED_INCLUDED",
                "message": (
                    f"{len(assisted)} of the examples contain text that began as a model's draft"
                    + (f" ({', '.join(models)})" if models else "")
                    + ". Check the terms of the model's provider before you train another model on them."
                ),
                "models": models,
                "examples": len(assisted),
            }
        )
    if alone:
        found.append(
            {
                "code": "PAIR_INCOMPLETE",
                "message": f"{len(alone)} of the examples belong to a contrast pair whose other half is not in the selection (not approved, or filtered out).",
                "trajectories": alone,
            }
        )
    return found


def plan(facts: list[dict[str, Any]], recipe: Recipe) -> dict[str, Any]:
    """Everything a version is, short of the frozen examples: who is in, in which group and split, and the counts."""
    chosen, left_out = choose(facts, recipe)
    groups = group_keys(chosen)
    splits = assign(groups, recipe.split_seed, recipe.ratios)
    counts = tally(chosen, groups, splits)
    by_id = {fact["trajectory_id"]: fact for fact in chosen}
    return {
        "chosen": [by_id[trajectory_id] for trajectory_id in order(list(by_id), recipe.split_seed)],
        "groups": groups,
        "splits": splits,
        "counts": counts,
        "warnings": warnings_of(chosen, recipe, counts),
        "left_out": {
            "evaluation_tasks": len(left_out),
            "evaluation_task_ids": sorted({fact["task_id"] for fact in left_out}),
            "filtered": len(facts) - len(chosen) - len(left_out),
        },
    }


def available(facts: list[dict[str, Any]]) -> dict[str, Any]:
    """The values the approved trajectories of a project really have, with how often: what a filter can select."""
    authors: dict[str, dict[str, Any]] = {}
    for fact in facts:
        if fact["author_id"]:
            entry = authors.setdefault(fact["author_id"], {"id": fact["author_id"], "name": fact["author"], "count": 0})
            entry["count"] += 1
    return {
        "approved": len(facts),
        "gyms": _count(facts, "gym_id"),
        "difficulties": _count(facts, "difficulty"),
        "risk_types": _count(facts, "risk_types"),
        "expected_behaviors": _count(facts, "expected_behavior"),
        "severities": _count(facts, "severity"),
        "turn_tags": _count(facts, "turn_tags"),
        "review": _count(facts, "review"),
        "authorship": _count(facts, "authorship"),
        "safety_relevant": sum(1 for fact in facts if fact["safety_relevant"]),
        "evaluation_tasks": sum(1 for fact in facts if fact["evaluation_task"]),
        "authors": sorted(authors.values(), key=lambda entry: str(entry["name"] or "")),
    }


async def preview(session: AsyncSession, data: Any) -> dict[str, Any]:
    """What a version made with this recipe would hold. Nothing is stored."""
    body: Selection = _parse(Selection, data, "The selection")
    project = await projects.get_project(session, body.project_id)
    facts = await gather(session, await _approved(session, project.id))
    made = plan(facts, body.recipe)
    return {
        "project_id": project.id,
        "thinking_mode": project.thinking_mode,
        "recipe": body.recipe.model_dump(mode="json"),
        "available": available(facts),
        "counts": made["counts"],
        "warnings": made["warnings"],
        "left_out": made["left_out"],
        "too_many": made["counts"]["total"] > MAX_ITEMS,
    }


# --------------------------------------------------------------------------- frozen examples
def example_of(source: export.Source) -> dict[str, Any]:
    """What a line is built from, as plain data: this is what a version keeps."""
    return {
        "id": source.id,
        "turns": [turn.model_dump(mode="json") for turn in source.turns],
        "thinking_mode": source.thinking_mode,
        "system_message": source.system_message,
        "tools": source.tools,
        "gym": source.gym,
        "seed_database": source.seed_database,
        "project_id": source.project_id,
        "task_id": source.task_id,
        "version": source.version,
        "review": source.review,
        "safety": source.safety,
    }


def source_of(example: dict[str, Any]) -> export.Source:
    return export.Source(**{**example, "turns": [SftTurn.model_validate(turn) for turn in example["turns"]]})


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def version_hash(items: list[tuple[str, str]], thinking_mode: bool) -> str:
    """Over the examples and their splits in the order of the lines. The file format is not part of it."""
    return _digest({"thinking_mode": thinking_mode, "items": [[content, split] for content, split in items]})


async def _freeze(
    platform: PlatformContext, session: AsyncSession, dataset: SftDataset, project: SftProject, recipe: Recipe, actor: User, note: str
) -> SftDatasetVersion:
    rows = {row.id: row for row in await _approved(session, project.id)}
    made = plan(await gather(session, list(rows.values())), recipe)
    chosen: list[dict[str, Any]] = made["chosen"]
    if not chosen:
        raise Conflict(
            "No approved trajectory of this project matches the selection, so there is nothing to put into a dataset.",
            details={"code": "NOTHING_SELECTED", "left_out": made["left_out"]},
        )
    if len(chosen) > MAX_ITEMS:
        raise Invalid(f"The selection holds {len(chosen)} trajectories; a version holds at most {MAX_ITEMS}. Narrow the filters.", details={"code": "TOO_MANY"})

    dataset.versions += 1
    version = SftDatasetVersion(
        dataset_id=dataset.id,
        version=dataset.versions,
        recipe=recipe.model_dump(mode="json"),
        thinking_mode=project.thinking_mode,
        counts=made["counts"],
        warnings=made["warnings"],
        content_hash="",
        note=note.strip(),
        created_by=actor.id,
    )
    session.add(version)
    await session.flush()

    # The instructions and tools are read from a copy of the environment; conversations with the same settings share one.
    contexts: dict[str, dict[str, Any]] = {}
    hashes: list[tuple[str, str]] = []
    for position, fact in enumerate(chosen):
        row = rows[fact["trajectory_id"]]
        key = _digest([row.gym_id, row.gym_version, row.task_id, row.settings])
        if key not in contexts:
            try:
                contexts[key] = await trajectories.context_of(platform, session, row)
            except DomainError as exc:
                raise Conflict(
                    f"The environment of “{row.title or row.id}” cannot be read any more ({exc.message}), so its example cannot be frozen. Leave it out with a filter, or restore what it needs.",
                    details={"code": "EXAMPLE_UNAVAILABLE", "trajectory_id": row.id},
                ) from exc
        source = submission.line_source(row, contexts[key], review=fact["review"])
        for fmt in export.FORMATS:
            problems = export.problems(export.build(source, fmt), fmt)
            if problems:
                raise Invalid(
                    f"“{row.title or row.id}” does not pass the schema of the {fmt} format: {'; '.join(problems[:3])}",
                    details={"code": "EXPORT_INVALID", "trajectory_id": row.id, "format": fmt, "errors": problems},
                )
        example = example_of(source)
        content = _digest(example)
        split = made["splits"][row.id]
        hashes.append((content, split))
        session.add(
            SftDatasetItem(
                version_id=version.id,
                trajectory_id=row.id,
                trajectory_version=row.version,
                split=split,
                group_key=made["groups"][row.id][:140],
                position=position,
                content_hash=content,
                facts=fact,
                example=example,
            )
        )
    version.content_hash = version_hash(hashes, project.thinking_mode)
    return version


# --------------------------------------------------------------------------- datasets
def _may_manage(row: SftDataset, actor: User) -> bool:
    return actor.role == "admin" or row.created_by == actor.id


async def get_dataset(session: AsyncSession, dataset_id: str) -> SftDataset:
    row = await session.get(SftDataset, dataset_id)
    if row is None:
        raise NotFound(f"No dataset '{dataset_id}'.")
    return row


async def get_version(session: AsyncSession, dataset_id: str, number: int) -> SftDatasetVersion:
    row = await session.scalar(select(SftDatasetVersion).where(SftDatasetVersion.dataset_id == dataset_id, SftDatasetVersion.version == number))
    if row is None:
        raise NotFound(f"The dataset has no version {number}.")
    return row


def version_summary(row: SftDatasetVersion, creator: str | None = None) -> dict[str, Any]:
    return {
        "id": row.id,
        "version": row.version,
        "recipe": row.recipe,
        "thinking_mode": row.thinking_mode,
        "counts": row.counts,
        "warnings": row.warnings,
        "content_hash": row.content_hash,
        "note": row.note,
        "created_at": row.created_at,
        "created_by": creator,
    }


async def _serialize(session: AsyncSession, rows: list[SftDataset], actor: User, *, with_versions: bool = False) -> list[dict[str, Any]]:
    if not rows:
        return []
    ids = [row.id for row in rows]
    versions = list((await session.scalars(select(SftDatasetVersion).where(SftDatasetVersion.dataset_id.in_(ids)).order_by(SftDatasetVersion.version.desc()))).all())
    project_ids = {row.project_id for row in rows}
    found = (await session.scalars(select(SftProject).where(SftProject.id.in_(project_ids)))).all()
    project_of = {project.id: project for project in found}
    names = await trajectories.user_names(session, {row.created_by for row in rows} | {version.created_by for version in versions})
    by_dataset: dict[str, list[SftDatasetVersion]] = {}
    for version in versions:
        by_dataset.setdefault(version.dataset_id, []).append(version)
    out = []
    for row in rows:
        own = by_dataset.get(row.id, [])
        project = project_of.get(row.project_id)
        entry: dict[str, Any] = {
            "id": row.id,
            "project_id": row.project_id,
            "project_name": project.name if project is not None else None,
            "export_format": project.export_format if project is not None else "openai",
            "thinking_field": project.thinking_field if project is not None else export.DEFAULT_THINKING_FIELD,
            "name": row.name,
            "description": row.description,
            "versions": row.versions,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "created_by": names.get(row.created_by or ""),
            "can_manage": _may_manage(row, actor),
            "latest": version_summary(own[0], names.get(own[0].created_by or "")) if own else None,
        }
        if with_versions:
            entry["history"] = [version_summary(version, names.get(version.created_by or "")) for version in own]
        out.append(entry)
    return out


async def list_datasets(session: AsyncSession, actor: User, *, project_id: str | None = None) -> list[dict[str, Any]]:
    statement = select(SftDataset).order_by(SftDataset.updated_at.desc())
    if project_id:
        statement = statement.where(SftDataset.project_id == project_id)
    return await _serialize(session, list((await session.scalars(statement.limit(500))).all()), actor)


async def detail(session: AsyncSession, actor: User, dataset_id: str) -> dict[str, Any]:
    return (await _serialize(session, [await get_dataset(session, dataset_id)], actor, with_versions=True))[0]


async def create(platform: PlatformContext, session: AsyncSession, actor: User, data: Any) -> SftDataset:
    """A new dataset with its first version."""
    body: NewDataset = _parse(NewDataset, data, "The dataset")
    project = await projects.get_project(session, body.project_id)
    name = body.name.strip()
    if not name:
        raise Invalid("A dataset needs a name.")
    taken = await session.scalar(select(func.count()).select_from(SftDataset).where(SftDataset.project_id == project.id, func.lower(SftDataset.name) == name.lower()))
    if taken:
        raise Conflict(f"This project already has a dataset called “{name}”. Add a version to it instead.", details={"code": "NAME_TAKEN"})
    row = SftDataset(project_id=project.id, name=name, description=body.description.strip(), versions=0, created_by=actor.id)
    session.add(row)
    await session.flush()
    await _freeze(platform, session, row, project, body.recipe, actor, body.note)
    return row


async def add_version(platform: PlatformContext, session: AsyncSession, actor: User, dataset_id: str, data: Any) -> SftDatasetVersion:
    """A further version of a dataset: the selection is made again, now, with the recipe that is sent."""
    body: NewVersion = _parse(NewVersion, data, "The version")
    row = await get_dataset(session, dataset_id)
    if not _may_manage(row, actor):
        raise Forbidden("Only the person who created this dataset, or an administrator, can add a version.")
    project = await projects.get_project(session, row.project_id)
    return await _freeze(platform, session, row, project, body.recipe, actor, body.note)


async def change(session: AsyncSession, actor: User, dataset_id: str, *, name: str | None = None, description: str | None = None) -> SftDataset:
    """The name and the description are labels; what a version holds cannot be changed."""
    row = await get_dataset(session, dataset_id)
    if not _may_manage(row, actor):
        raise Forbidden("Only the person who created this dataset, or an administrator, can change it.")
    if name is not None:
        if not name.strip():
            raise Invalid("A dataset needs a name.")
        row.name = name.strip()
    if description is not None:
        row.description = description.strip()
    return row


async def remove(session: AsyncSession, actor: User, dataset_id: str) -> None:
    row = await get_dataset(session, dataset_id)
    if not _may_manage(row, actor):
        raise Forbidden("Only the person who created this dataset, or an administrator, can delete it.")
    versions = select(SftDatasetVersion.id).where(SftDatasetVersion.dataset_id == row.id)
    await session.execute(delete(SftDatasetItem).where(SftDatasetItem.version_id.in_(versions)))
    await session.execute(delete(SftDatasetVersion).where(SftDatasetVersion.dataset_id == row.id))
    await session.delete(row)


async def count_for_project(session: AsyncSession, project_id: str) -> int:
    return int(await session.scalar(select(func.count()).select_from(SftDataset).where(SftDataset.project_id == project_id)) or 0)


async def items(session: AsyncSession, dataset_id: str, number: int, *, split: str | None = None, limit: int = 100, offset: int = 0) -> dict[str, Any]:
    """The examples of a version, in the order of the lines, without their text."""
    version = await get_version(session, dataset_id, number)
    if split is not None and split not in SPLITS:
        raise Invalid(f"A split is one of {', '.join(SPLITS)}.")
    where = [SftDatasetItem.version_id == version.id] + ([SftDatasetItem.split == split] if split else [])
    total = int(await session.scalar(select(func.count()).select_from(SftDatasetItem).where(*where)) or 0)
    rows = list((await session.scalars(select(SftDatasetItem).where(*where).order_by(SftDatasetItem.position).limit(limit).offset(offset))).all())
    ids = {row.trajectory_id for row in rows}
    existing = set((await session.scalars(select(SftTrajectory.id).where(SftTrajectory.id.in_(ids)))).all()) if ids else set()
    return {
        "total": total,
        "items": [
            {
                "trajectory_id": row.trajectory_id,
                "trajectory_version": row.trajectory_version,
                #: False once the trajectory was deleted; the example is kept all the same.
                "trajectory_exists": row.trajectory_id in existing,
                "split": row.split,
                "group": row.group_key,
                "position": row.position,
                "content_hash": row.content_hash,
                **{key: row.facts.get(key) for key in ("title", "gym", "task_id", "task_name", "difficulty", "evaluation_task", "risk_types", "expected_behavior", "author", "review", "authorship", "tool_calls")},
            }
            for row in rows
        ],
    }


# --------------------------------------------------------------------------- files
def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "dataset"


async def export_files(
    session: AsyncSession,
    dataset_id: str,
    number: int,
    *,
    fmt: str | None = None,
    thinking_field: str | None = None,
    strip_thinking: bool = False,
) -> dict[str, Any]:
    """The files of a version in one format: a JSONL file per split and the manifest.

    Every line is built from the frozen example and checked against its schema; one line that fails means no
    file at all. The same version with the same settings gives the same bytes.
    """
    dataset = await get_dataset(session, dataset_id)
    version = await get_version(session, dataset_id, number)
    project = await projects.get_project(session, dataset.project_id)
    fmt, key = fmt or project.export_format, thinking_field or project.thinking_field
    export.check_format(fmt, key)
    if strip_thinking and not version.thinking_mode:
        raise Invalid("This dataset was written without thinking mode, so there is no thinking to leave out.", details={"code": "NO_THINKING"})
    rows = list((await session.scalars(select(SftDatasetItem).where(SftDatasetItem.version_id == version.id).order_by(SftDatasetItem.position))).all())
    lines: dict[str, list[str]] = {name: [] for name in SPLITS}
    for row in rows:
        source = source_of(row.example)
        line = export.build(source, fmt, thinking_field=key, strip_thinking=strip_thinking)
        problems = export.problems(line, fmt, key)
        if problems:
            raise Invalid(
                f"The example of “{row.facts.get('title') or row.trajectory_id}” does not pass the schema: {'; '.join(problems[:3])}. No file was written.",
                details={"code": "EXPORT_INVALID", "trajectory_id": row.trajectory_id, "errors": problems},
            )
        lines[row.split].append(export.text(line))
    files = {f"{name}.jsonl": ("".join(text + "\n" for text in lines[name])).encode("utf-8") for name in SPLITS}
    with_thinking = version.thinking_mode and not strip_thinking
    listed = [
        {"name": name, "split": name.removesuffix(".jsonl"), "lines": len(lines[name.removesuffix(".jsonl")]), "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
        for name, content in files.items()
    ]
    manifest = {
        "dataset": {"id": dataset.id, "name": dataset.name},
        "dataset_version": version.version,
        "dataset_version_id": version.id,
        "created_at": version.created_at.isoformat() if version.created_at else None,
        "project": {"id": project.id, "name": project.name},
        "format": fmt,
        "schema_version": export.SCHEMA_VERSION,
        "thinking_mode": version.thinking_mode,
        "thinking_stripped": bool(version.thinking_mode and strip_thinking),
        #: The key the thinking is written under; ``null`` when no line has thinking.
        "thinking_field": key if with_thinking else None,
        "split": {"seed": version.recipe["split_seed"], "ratios": version.recipe["ratios"], "grouped_by": ["task", "contrast_pair"]},
        "filters": version.recipe["filters"],
        "evaluation_tasks": {
            "included": bool(version.counts.get("evaluation_tasks")),
            "examples": version.counts.get("evaluation_tasks", 0),
            "tasks": next((warning.get("tasks", []) for warning in version.warnings if warning.get("code") == "EVALUATION_TASKS_INCLUDED"), []),
        },
        "counts": version.counts,
        "warnings": [{"code": warning.get("code"), "message": warning.get("message")} for warning in version.warnings],
        #: Of the examples and their splits; the same for every format of this version.
        "content_hash": version.content_hash,
        "files": listed,
        #: Of the files as they are written here: changes with the format and the thinking settings.
        "files_hash": _digest([[entry["name"], entry["sha256"]] for entry in listed]),
        "taxonomy_version": safety.taxonomy()["version"],
    }
    return {"name": f"{_slug(dataset.name)}-v{version.version}-{fmt}", "manifest": manifest, "files": files, "stamp": version.created_at}


def archive(made: dict[str, Any]) -> bytes:
    """The files and the manifest as one zip. Entry times are the version's, so the same export gives the same bytes."""
    stamp = made["stamp"]
    moment = (stamp.year, stamp.month, stamp.day, stamp.hour, stamp.minute, stamp.second - stamp.second % 2) if stamp is not None and stamp.year >= 1980 else (1980, 1, 1, 0, 0, 0)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        entries = {**made["files"], "manifest.json": (json.dumps(made["manifest"], indent=2, ensure_ascii=False) + "\n").encode("utf-8")}
        for name, content in entries.items():
            info = zipfile.ZipInfo(name, date_time=moment)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            bundle.writestr(info, content)
    return buffer.getvalue()
