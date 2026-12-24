"""SFT projects (D-73): the rules a set of hand-written training conversations follows.

The thinking mode decides the shape of every conversation in the project, so it can change only while the
project has no trajectory. The server enforces that, not the page.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from rlgym_core import SFT_EXPORT_FORMATS, sft_thinking_field_problem
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import utcnow
from ..errors import Conflict, Forbidden, Invalid, NotFound
from ..model_mgmt.service import usable_model
from ..models import ModelEntry, SftDataset, SftProject, SftTrajectory, User

#: The same number as ``checks.DEFAULT_DUPLICATE_THRESHOLD``; kept here so that projects need not import the checks.
DEFAULT_DUPLICATE_THRESHOLD = 0.8
THINKING_LOCKED = "The thinking mode cannot change any more: this project has trajectories that were written with it."


class RubricItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_\-]+$")
    label: str = Field(min_length=1, max_length=200)
    description: str = Field("", max_length=2000)
    max_score: int = Field(5, ge=1, le=100)


class ReviewPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: The author may approve their own work; such a trajectory is marked ``self_reviewed``.
    solo_mode: bool = False


class DraftingSetting(BaseModel):
    """Model-assisted drafting (D-93). Off unless a project switches it on and names the model."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    model_id: str | None = Field(None, max_length=26)


class ProjectData(BaseModel):
    """What a person sets on a project. Every field is optional in a change."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=10_000)
    guidelines: str | None = Field(None, max_length=200_000)
    rubric: list[RubricItem] | None = Field(None, max_length=50)
    default_gyms: list[str] | None = Field(None, max_length=50)
    default_system_message: str | None = Field(None, max_length=200_000)
    review_policy: ReviewPolicy | None = None
    thinking_mode: bool | None = None
    export_format: Literal["openai", "sharegpt"] | None = None
    thinking_field: str | None = Field(None, min_length=1, max_length=64, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    #: From which share of common three-word sequences two conversations of the project count as near-duplicates.
    duplicate_threshold: float | None = Field(None, ge=0.5, le=1.0)
    drafting: DraftingSetting | None = None


def _parse(data: Any) -> ProjectData:
    try:
        return ProjectData.model_validate(data)
    except ValidationError as exc:
        errors = [
            {"path": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
            for error in exc.errors(include_url=False, include_input=False)
        ]
        summary = "; ".join(f"{e['path']}: {e['message']}" for e in errors[:5])
        raise Invalid(f"The project is invalid: {summary}", details={"errors": errors}) from exc


async def get_project(session: AsyncSession, project_id: str) -> SftProject:
    row = await session.get(SftProject, project_id)
    if row is None:
        raise NotFound(f"SFT project {project_id!r} was not found.")
    return row


def may_manage(row: SftProject, actor: User) -> bool:
    return actor.role == "admin" or (actor.role == "researcher" and row.created_by == actor.id)


async def _managed(session: AsyncSession, project_id: str, actor: User) -> SftProject:
    row = await get_project(session, project_id)
    if not may_manage(row, actor):
        raise Forbidden("Only the person who created this project, or an administrator, can change it.")
    return row


async def trajectory_count(session: AsyncSession, project_id: str) -> int:
    return int(await session.scalar(select(func.count()).select_from(SftTrajectory).where(SftTrajectory.project_id == project_id)) or 0)


def _apply(row: SftProject, data: ProjectData, fields: set[str]) -> None:
    if "rubric" in fields and data.rubric is not None:
        ids = [item.id for item in data.rubric]
        if len(set(ids)) != len(ids):
            raise Invalid("Two rubric entries have the same id.")
        row.rubric = [item.model_dump() for item in data.rubric]
    if "review_policy" in fields and data.review_policy is not None:
        row.review_policy = data.review_policy.model_dump()
    if "default_gyms" in fields and data.default_gyms is not None:
        row.default_gyms = list(dict.fromkeys(data.default_gyms))
    if "default_system_message" in fields:
        # An empty text means "no default of the project": the task's or the gym's message is used.
        row.default_system_message = data.default_system_message or None
    if "thinking_field" in fields and data.thinking_field is not None:
        # The format can still be chosen when a dataset is exported, so the name has to work in every format.
        for fmt in SFT_EXPORT_FORMATS:
            problem = sft_thinking_field_problem(fmt, data.thinking_field)
            if problem:
                raise Invalid(problem, details={"code": "EXPORT_SETTING", "errors": [{"path": "thinking_field", "message": problem}]})
    if "duplicate_threshold" in fields and data.duplicate_threshold is not None:
        row.options = {**(row.options or {}), "duplicate_threshold": data.duplicate_threshold}
    for name in ("name", "description", "guidelines", "export_format", "thinking_field"):
        value = getattr(data, name)
        if name in fields and value is not None:
            setattr(row, name, value.strip() if name == "name" else value)


async def _apply_drafting(session: AsyncSession, row: SftProject, data: ProjectData) -> None:
    """Drafting can be switched on only with a model that can write: it exists, is enabled and is not the scripted one."""
    if "drafting" not in data.model_fields_set or data.drafting is None:
        return
    wanted = data.drafting
    if wanted.enabled:
        if not wanted.model_id:
            message = "Choose the model that writes the drafts."
            raise Invalid(message, details={"code": "DRAFT_MODEL", "errors": [{"path": "drafting.model_id", "message": message}]})
        try:
            await usable_model(session, wanted.model_id)
        except Invalid as exc:
            raise Invalid(exc.message, details={"code": "DRAFT_MODEL", "errors": [{"path": "drafting.model_id", "message": exc.message}]}) from exc
    row.drafting = wanted.model_dump()


async def create(session: AsyncSession, actor: User, data: Any) -> SftProject:
    parsed = _parse(data)
    if not parsed.name or not parsed.name.strip():
        raise Invalid("A project needs a name.", details={"errors": [{"path": "name", "message": "A project needs a name."}]})
    row = SftProject(name=parsed.name.strip(), created_by=actor.id, thinking_mode=bool(parsed.thinking_mode), review_policy=ReviewPolicy().model_dump())
    _apply(row, parsed, parsed.model_fields_set)
    await _apply_drafting(session, row, parsed)
    session.add(row)
    await session.flush()
    return row


async def change(session: AsyncSession, actor: User, project_id: str, data: Any) -> SftProject:
    row = await _managed(session, project_id, actor)
    parsed = _parse(data)
    fields = parsed.model_fields_set
    if "thinking_mode" in fields and parsed.thinking_mode is not None and parsed.thinking_mode != row.thinking_mode:
        if row.thinking_locked_at is not None or await trajectory_count(session, row.id):
            raise Conflict(THINKING_LOCKED, details={"code": "THINKING_MODE_LOCKED"})
        row.thinking_mode = parsed.thinking_mode
    _apply(row, parsed, fields)
    await _apply_drafting(session, row, parsed)
    return row


async def lock_thinking(session: AsyncSession, row: SftProject) -> None:
    """Called when a trajectory is created. From here on the project's conversations have one shape."""
    if row.thinking_locked_at is None:
        row.thinking_locked_at = utcnow()


async def set_archived(session: AsyncSession, actor: User, project_id: str, archived: bool) -> SftProject:
    row = await _managed(session, project_id, actor)
    row.archived_at = (row.archived_at or utcnow()) if archived else None
    return row


async def remove(session: AsyncSession, actor: User, project_id: str) -> None:
    row = await _managed(session, project_id, actor)
    if await trajectory_count(session, row.id):
        raise Conflict("This project has trajectories. Delete them first, or archive the project.", details={"code": "NOT_EMPTY"})
    if await session.scalar(select(func.count()).select_from(SftDataset).where(SftDataset.project_id == row.id)):
        raise Conflict("This project has datasets. Delete them first, or archive the project.", details={"code": "HAS_DATASETS"})
    await session.delete(row)


def drafting_of(row: SftProject, model: ModelEntry | None) -> dict[str, Any]:
    """The drafting setting as the pages show it. ``usable`` is false when the model was deleted or disabled since."""
    setting = row.drafting or {}
    return {
        "enabled": bool(setting.get("enabled")),
        "model_id": setting.get("model_id"),
        "model_name": model.display_name if model is not None else None,
        "usable": bool(setting.get("enabled")) and model is not None and model.enabled and not model.is_scripted,
    }


async def drafting_model(session: AsyncSession, row: SftProject) -> ModelEntry | None:
    model_id = (row.drafting or {}).get("model_id")
    return await session.get(ModelEntry, model_id) if model_id else None


async def _models(session: AsyncSession, rows: list[SftProject]) -> dict[str, ModelEntry]:
    ids = {(row.drafting or {}).get("model_id") for row in rows} - {None}
    if not ids:
        return {}
    return {entry.id: entry for entry in (await session.scalars(select(ModelEntry).where(ModelEntry.id.in_(ids)))).all()}


def serialize(
    row: SftProject, actor: User, *, counts: dict[str, int] | None = None, owner: str | None = None, model: ModelEntry | None = None
) -> dict[str, Any]:
    counts = counts or {}
    return {
        "id": row.id,
        "name": row.name,
        "description": row.description,
        "guidelines": row.guidelines,
        "rubric": row.rubric,
        "default_gyms": row.default_gyms,
        "default_system_message": row.default_system_message,
        "review_policy": row.review_policy,
        "thinking_mode": row.thinking_mode,
        "thinking_locked": row.thinking_locked_at is not None,
        "export_format": row.export_format,
        "thinking_field": row.thinking_field,
        "duplicate_threshold": float((row.options or {}).get("duplicate_threshold") or DEFAULT_DUPLICATE_THRESHOLD),
        "drafting": drafting_of(row, model),
        "archived": row.archived_at is not None,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "created_by": row.created_by,
        "owner": owner,
        "can_manage": may_manage(row, actor),
        "trajectories": {"total": sum(counts.values()), "by_state": counts},
    }


async def _counts(session: AsyncSession, project_ids: list[str]) -> dict[str, dict[str, int]]:
    found: dict[str, dict[str, int]] = {}
    if not project_ids:
        return found
    statement = (
        select(SftTrajectory.project_id, SftTrajectory.state, func.count())
        .where(SftTrajectory.project_id.in_(project_ids))
        .group_by(SftTrajectory.project_id, SftTrajectory.state)
    )
    for project_id, state, count in (await session.execute(statement)).all():
        found.setdefault(project_id, {})[state] = int(count)
    return found


async def _owners(session: AsyncSession, rows: list[SftProject]) -> dict[str, str]:
    ids = {row.created_by for row in rows if row.created_by}
    if not ids:
        return {}
    return {user.id: user.name or user.email for user in (await session.scalars(select(User).where(User.id.in_(ids)))).all()}


async def list_projects(session: AsyncSession, actor: User, *, include_archived: bool = False) -> list[dict[str, Any]]:
    statement = select(SftProject).order_by(SftProject.updated_at.desc())
    if not include_archived:
        statement = statement.where(SftProject.archived_at.is_(None))
    rows = list((await session.scalars(statement.limit(500))).all())
    counts = await _counts(session, [row.id for row in rows])
    owners = await _owners(session, rows)
    models = await _models(session, rows)
    return [
        serialize(row, actor, counts=counts.get(row.id), owner=owners.get(row.created_by or ""), model=models.get((row.drafting or {}).get("model_id") or ""))
        for row in rows
    ]


async def detail(session: AsyncSession, actor: User, project_id: str) -> dict[str, Any]:
    row = await get_project(session, project_id)
    counts = await _counts(session, [row.id])
    owners = await _owners(session, [row])
    return serialize(row, actor, counts=counts.get(row.id), owner=owners.get(row.created_by or ""), model=await drafting_model(session, row))
