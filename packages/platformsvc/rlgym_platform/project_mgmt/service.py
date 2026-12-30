"""Client projects, their batches and what the batches hold (D-110).

A project is work for one client. It holds batches, and a batch is a named set of tasks of one kind:

* ``evals`` - tasks of the platform (the Tasks page: request, golden solution, verifiers);
* ``sft``   - trajectories written in the SFT module.

A batch only groups. It stores references, never copies: a task shown in a batch is the task as it is now,
and the same task may be in several batches. A reference whose task was deleted stays and says so. These
projects are not the projects of the SFT module (which hold guidelines and a rubric for writing) and these
batches are not the model runs of "Rollouts & Benchmarks".
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, Invalid, NotFound
from ..models import ClientBatch, ClientBatchItem, ClientProject, SftProject, SftTrajectory, Task, User
from ..task_mgmt import service as task_service

KINDS = ("evals", "sft")
MAX_ITEMS_PER_CALL = 500


class ProjectData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(None, min_length=1, max_length=200)
    client: str | None = Field(None, max_length=200)
    description: str | None = Field(None, max_length=10_000)


class BatchData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(None, min_length=1, max_length=200)
    #: Set when the batch is created; a batch never changes its kind.
    kind: Literal["evals", "sft"] | None = None
    description: str | None = Field(None, max_length=10_000)


class ItemsData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[str] = Field(min_length=1, max_length=MAX_ITEMS_PER_CALL)


def _parse(model: type[BaseModel], data: Any, what: str) -> Any:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        errors = [{"path": ".".join(str(part) for part in error["loc"]), "message": error["msg"]} for error in exc.errors(include_url=False, include_input=False)]
        raise Invalid(f"The {what} is not filled in correctly.", details={"errors": errors}) from exc


async def _names(session: AsyncSession, user_ids: set[str | None]) -> dict[str, str]:
    wanted = {user_id for user_id in user_ids if user_id}
    if not wanted:
        return {}
    return {user.id: user.name or user.email for user in (await session.scalars(select(User).where(User.id.in_(wanted)))).all()}


# --------------------------------------------------------------------------- projects
async def get_project(session: AsyncSession, project_id: str) -> ClientProject:
    row = await session.get(ClientProject, project_id)
    if row is None:
        raise NotFound(f"Project {project_id!r} was not found.")
    return row


async def _batch_counts(session: AsyncSession, batch_ids: list[str]) -> dict[str, int]:
    if not batch_ids:
        return {}
    rows = await session.execute(select(ClientBatchItem.batch_id, func.count()).where(ClientBatchItem.batch_id.in_(batch_ids)).group_by(ClientBatchItem.batch_id))
    return {batch_id: count for batch_id, count in rows.all()}


def _batch(row: ClientBatch, items: int, created_by: str | None = None) -> dict[str, Any]:
    return {
        "id": row.id,
        "project_id": row.project_id,
        "name": row.name,
        "kind": row.kind,
        "description": row.description,
        "items": items,
        "created_by": created_by,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _project(row: ClientProject, batches: list[dict[str, Any]], created_by: str | None) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "client": row.client,
        "description": row.description,
        "created_by": created_by,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "batch_count": len(batches),
        "task_count": sum(batch["items"] for batch in batches),
        "kinds": {kind: sum(1 for batch in batches if batch["kind"] == kind) for kind in KINDS},
    }


async def list_projects(session: AsyncSession, *, q: str | None = None) -> list[dict[str, Any]]:
    statement = select(ClientProject).order_by(ClientProject.updated_at.desc(), ClientProject.id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        statement = statement.where(ClientProject.name.ilike(like) | ClientProject.client.ilike(like))
    rows = list((await session.scalars(statement)).all())
    if not rows:
        return []
    batches = list((await session.scalars(select(ClientBatch).where(ClientBatch.project_id.in_([row.id for row in rows])))).all())
    counts = await _batch_counts(session, [batch.id for batch in batches])
    names = await _names(session, {row.created_by for row in rows})
    return [_project(row, [_batch(batch, counts.get(batch.id, 0)) for batch in batches if batch.project_id == row.id], names.get(row.created_by or "")) for row in rows]


async def project_detail(session: AsyncSession, project_id: str) -> dict[str, Any]:
    row = await get_project(session, project_id)
    batches = list((await session.scalars(select(ClientBatch).where(ClientBatch.project_id == row.id).order_by(ClientBatch.created_at, ClientBatch.id))).all())
    counts = await _batch_counts(session, [batch.id for batch in batches])
    names = await _names(session, {row.created_by} | {batch.created_by for batch in batches})
    listed = [_batch(batch, counts.get(batch.id, 0), names.get(batch.created_by or "")) for batch in batches]
    return {**_project(row, listed, names.get(row.created_by or "")), "batches": listed}


async def create_project(session: AsyncSession, actor: User, data: Any) -> ClientProject:
    parsed = _parse(ProjectData, data, "project")
    if not parsed.name:
        raise Invalid("A project needs a name.", details={"errors": [{"path": "name", "message": "A project needs a name."}]})
    row = ClientProject(name=parsed.name, client=parsed.client or "", description=parsed.description or "", created_by=actor.id)
    session.add(row)
    await session.flush()
    return row


async def update_project(session: AsyncSession, project_id: str, data: Any) -> ClientProject:
    row = await get_project(session, project_id)
    parsed = _parse(ProjectData, data, "project")
    for field in parsed.model_fields_set:
        value = getattr(parsed, field)
        if field == "name" and not value:
            raise Invalid("A project needs a name.")
        setattr(row, field, value or "")
    row.updated_at = utcnow()
    return row


async def delete_project(session: AsyncSession, project_id: str) -> dict[str, int]:
    """Removes the project with its batches. The tasks and trajectories the batches pointed at are not touched."""
    row = await get_project(session, project_id)
    batch_ids = list((await session.scalars(select(ClientBatch.id).where(ClientBatch.project_id == row.id))).all())
    if batch_ids:
        await session.execute(delete(ClientBatchItem).where(ClientBatchItem.batch_id.in_(batch_ids)))
        await session.execute(delete(ClientBatch).where(ClientBatch.id.in_(batch_ids)))
    await session.delete(row)
    return {"batches": len(batch_ids)}


# --------------------------------------------------------------------------- batches
async def get_batch(session: AsyncSession, project_id: str, batch_id: str) -> ClientBatch:
    row = await session.get(ClientBatch, batch_id)
    if row is None or row.project_id != project_id:
        raise NotFound(f"Batch {batch_id!r} was not found in this project.")
    return row


async def _name_free(session: AsyncSession, project_id: str, name: str, *, besides: str | None = None) -> None:
    statement = select(ClientBatch.id).where(ClientBatch.project_id == project_id, func.lower(ClientBatch.name) == name.lower())
    if besides:
        statement = statement.where(ClientBatch.id != besides)
    if (await session.scalars(statement)).first() is not None:
        raise Conflict(f"This project already has a batch named {name!r}.", details={"code": "NAME_TAKEN"})


async def create_batch(session: AsyncSession, actor: User, project_id: str, data: Any) -> ClientBatch:
    project = await get_project(session, project_id)
    parsed = _parse(BatchData, data, "batch")
    if not parsed.name or parsed.kind is None:
        raise Invalid("A batch needs a name and a kind: 'evals' or 'sft'.")
    await _name_free(session, project.id, parsed.name)
    row = ClientBatch(project_id=project.id, name=parsed.name, kind=parsed.kind, description=parsed.description or "", created_by=actor.id)
    session.add(row)
    project.updated_at = utcnow()
    await session.flush()
    return row


async def update_batch(session: AsyncSession, project_id: str, batch_id: str, data: Any) -> ClientBatch:
    row = await get_batch(session, project_id, batch_id)
    parsed = _parse(BatchData, data, "batch")
    if "kind" in parsed.model_fields_set and parsed.kind != row.kind:
        raise Conflict("A batch does not change its kind. Make a new batch instead.", details={"code": "KIND_FIXED"})
    if "name" in parsed.model_fields_set:
        if not parsed.name:
            raise Invalid("A batch needs a name.")
        await _name_free(session, project_id, parsed.name, besides=row.id)
        row.name = parsed.name
    if "description" in parsed.model_fields_set:
        row.description = parsed.description or ""
    row.updated_at = utcnow()
    return row


async def delete_batch(session: AsyncSession, project_id: str, batch_id: str) -> None:
    row = await get_batch(session, project_id, batch_id)
    await session.execute(delete(ClientBatchItem).where(ClientBatchItem.batch_id == row.id))
    await session.delete(row)


# --------------------------------------------------------------------------- what a batch holds
async def _resolved(platform: PlatformContext, session: AsyncSession, kind: str, items: list[ClientBatchItem]) -> list[dict[str, Any]]:
    """Each reference with the task as it is now; ``exists`` is false when it was deleted since."""
    ids = [item.ref_id for item in items]
    found: dict[str, dict[str, Any]] = {}
    if ids and kind == "evals":
        for task in (await session.scalars(select(Task).where(Task.id.in_(ids)))).all():
            status, stale = task_service.effective_validation(platform, task)
            found[task.id] = {
                "name": task.name,
                "gym_id": task.gym_id,
                "difficulty": task.difficulty,
                "category": task.category,
                "validation_status": status,
                "validation_stale": stale,
                "archived": task.archived,
                "source": task.source,
            }
    elif ids:
        rows = list((await session.scalars(select(SftTrajectory).where(SftTrajectory.id.in_(ids)))).all())
        projects = {p.id: p.name for p in (await session.scalars(select(SftProject).where(SftProject.id.in_({row.project_id for row in rows})))).all()} if rows else {}
        authors = await _names(session, {row.author_id for row in rows})
        for row in rows:
            found[row.id] = {
                "name": row.title or "Untitled trajectory",
                "state": row.state,
                "sft_project_id": row.project_id,
                "sft_project": projects.get(row.project_id),
                "author": authors.get(row.author_id or ""),
                "gym_id": (row.settings or {}).get("gym", {}).get("id"),
            }
    return [{"id": item.id, "ref_id": item.ref_id, "added_at": item.created_at, "exists": item.ref_id in found, **found.get(item.ref_id, {})} for item in items]


async def _items(session: AsyncSession, batch_id: str) -> list[ClientBatchItem]:
    return list((await session.scalars(select(ClientBatchItem).where(ClientBatchItem.batch_id == batch_id).order_by(ClientBatchItem.position, ClientBatchItem.id))).all())


async def batch_detail(platform: PlatformContext, session: AsyncSession, project_id: str, batch_id: str) -> dict[str, Any]:
    row = await get_batch(session, project_id, batch_id)
    project = await get_project(session, project_id)
    items = await _items(session, row.id)
    names = await _names(session, {row.created_by})
    return {
        **_batch(row, len(items), names.get(row.created_by or "")),
        "project": {"id": project.id, "name": project.name, "client": project.client},
        "tasks": await _resolved(platform, session, row.kind, items),
    }


async def add_items(session: AsyncSession, actor: User, project_id: str, batch_id: str, data: Any) -> dict[str, int]:
    """Put tasks into a batch. What is already in it is skipped; an id that names nothing of the batch's kind is refused."""
    row = await get_batch(session, project_id, batch_id)
    wanted = list(dict.fromkeys(_parse(ItemsData, data, "list of tasks").ids))
    model, what = (Task, "task") if row.kind == "evals" else (SftTrajectory, "SFT trajectory")
    known = set((await session.scalars(select(model.id).where(model.id.in_(wanted)))).all())
    unknown = [ref for ref in wanted if ref not in known]
    if unknown:
        raise Invalid(
            f"This is {'an evals' if row.kind == 'evals' else 'an SFT'} batch: {len(unknown)} of the ids name no {what}.",
            details={"code": "UNKNOWN_TASKS", "unknown": unknown[:50]},
        )
    present = {item.ref_id: item for item in await _items(session, row.id)}
    position = max((item.position for item in present.values()), default=-1)
    added = 0
    for ref in wanted:
        if ref in present:
            continue
        position += 1
        session.add(ClientBatchItem(batch_id=row.id, ref_id=ref, position=position, added_by=actor.id))
        added += 1
    if added:
        row.updated_at = utcnow()
        (await get_project(session, project_id)).updated_at = utcnow()
    return {"added": added, "already_there": len(wanted) - added}


async def remove_items(session: AsyncSession, project_id: str, batch_id: str, data: Any) -> dict[str, int]:
    """Take tasks out of a batch. The tasks themselves stay."""
    row = await get_batch(session, project_id, batch_id)
    wanted = set(_parse(ItemsData, data, "list of tasks").ids)
    gone = [item for item in await _items(session, row.id) if item.ref_id in wanted]
    for item in gone:
        await session.delete(item)
    if gone:
        row.updated_at = utcnow()
    return {"removed": len(gone)}
