"""Client projects: a project for a client, its batches, and the tasks a batch holds (D-110)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request
from rlgym_platform.context import PlatformContext
from rlgym_platform.models import User
from rlgym_platform.project_mgmt import service

from ..deps import get_platform, log_action, researcher, viewer

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", summary="Client projects, the most recently changed first")
async def list_projects(q: str | None = Query(None, max_length=200), _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await service.list_projects(session, q=q)}


@router.post("", status_code=201, summary="Create a project for a client")
async def create_project(request: Request, body: dict[str, Any] = Body(...), actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await service.create_project(session, actor, body)
        await log_action(session, request, "project.created", actor=actor, target_type="client_project", target_id=row.id, detail={"name": row.name, "client": row.client})
        return await service.project_detail(session, row.id)


@router.get("/{project_id}", summary="One project with its batches")
async def get_project(project_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await service.project_detail(session, project_id)


@router.patch("/{project_id}", summary="Change a project's name, client or description")
async def update_project(
    project_id: str, request: Request, body: dict[str, Any] = Body(...), actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        await service.update_project(session, project_id, body)
        await log_action(session, request, "project.updated", actor=actor, target_type="client_project", target_id=project_id)
        return await service.project_detail(session, project_id)


@router.delete("/{project_id}", status_code=204, summary="Delete a project and its batches. The tasks the batches pointed at stay")
async def delete_project(project_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> None:
    async with platform.session() as session:
        removed = await service.delete_project(session, project_id)
        await log_action(session, request, "project.deleted", actor=actor, target_type="client_project", target_id=project_id, detail=removed)


@router.post("/{project_id}/batches", status_code=201, summary="Add a batch to a project: an evals batch (tasks) or an SFT batch (trajectories)")
async def create_batch(
    project_id: str, request: Request, body: dict[str, Any] = Body(...), actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        row = await service.create_batch(session, actor, project_id, body)
        await log_action(session, request, "project.batch.created", actor=actor, target_type="client_batch", target_id=row.id, detail={"project": project_id, "kind": row.kind})
        return await service.batch_detail(platform, session, project_id, row.id)


@router.get("/{project_id}/batches/{batch_id}", summary="One batch with the tasks it holds, each as it is now")
async def get_batch(project_id: str, batch_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await service.batch_detail(platform, session, project_id, batch_id)


@router.patch("/{project_id}/batches/{batch_id}", summary="Change a batch's name or description")
async def update_batch(
    project_id: str, batch_id: str, request: Request, body: dict[str, Any] = Body(...), actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        await service.update_batch(session, project_id, batch_id, body)
        await log_action(session, request, "project.batch.updated", actor=actor, target_type="client_batch", target_id=batch_id)
        return await service.batch_detail(platform, session, project_id, batch_id)


@router.delete("/{project_id}/batches/{batch_id}", status_code=204, summary="Delete a batch. The tasks it pointed at stay")
async def delete_batch(project_id: str, batch_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> None:
    async with platform.session() as session:
        await service.delete_batch(session, project_id, batch_id)
        await log_action(session, request, "project.batch.deleted", actor=actor, target_type="client_batch", target_id=batch_id, detail={"project": project_id})


@router.post("/{project_id}/batches/{batch_id}/tasks", summary="Put tasks into a batch (ids of tasks, or of SFT trajectories for an SFT batch)")
async def add_tasks(
    project_id: str, batch_id: str, request: Request, body: dict[str, Any] = Body(...), actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        result = await service.add_items(session, actor, project_id, batch_id, body)
        await log_action(session, request, "project.batch.tasks_added", actor=actor, target_type="client_batch", target_id=batch_id, detail=result)
        return {**result, "batch": await service.batch_detail(platform, session, project_id, batch_id)}


@router.post("/{project_id}/batches/{batch_id}/tasks/remove", summary="Take tasks out of a batch. The tasks themselves stay")
async def remove_tasks(
    project_id: str, batch_id: str, request: Request, body: dict[str, Any] = Body(...), actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        result = await service.remove_items(session, project_id, batch_id, body)
        await log_action(session, request, "project.batch.tasks_removed", actor=actor, target_type="client_batch", target_id=batch_id, detail=result)
        return {**result, "batch": await service.batch_detail(platform, session, project_id, batch_id)}
