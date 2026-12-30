"""Tasks (spec §14): CRUD, instruction preview, verifier dry-run, oracle validation."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.errors import Unavailable
from rlgym_platform.models import User
from rlgym_platform.review_mgmt import service as reviews
from rlgym_platform.task_mgmt import service, validation, workbench

from ..deps import get_platform, limited, log_action, researcher, viewer

router = APIRouter(tags=["tasks"])


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TaskBody(Payload):
    #: A TaskDefinition (see `schemas/task_definition.schema.json`).
    definition: dict[str, Any]
    default_model_id: str | None = None
    #: Queue oracle validation right after saving.
    validate_now: bool = False


class DefinitionBody(Payload):
    definition: dict[str, Any]


class VerifierTestBody(Payload):
    definition: dict[str, Any]
    #: Evaluate against the current state of this environment instance instead of replaying the oracle.
    instance_id: str | None = None


class WorkbenchBody(Payload):
    #: The task as it stands in the form. It may be incomplete: only its gym is needed.
    definition: dict[str, Any]
    #: The working copy to start again. Left out (or no longer there): a new one is made.
    instance_id: str | None = None
    #: Run the golden solution on the fresh copy.
    with_solution: bool = True


class VerifierTrialBody(Payload):
    definition: dict[str, Any]
    #: Only these verifiers; all of them when left out.
    verifier_ids: list[str] | None = Field(None, max_length=200)
    #: Try them on this working copy as it is now, instead of before and after the golden solution.
    instance_id: str | None = None


class DuplicateBody(Payload):
    name: str | None = Field(None, max_length=200)


async def _queue_validation(platform: PlatformContext, task_id: str) -> bool:
    try:
        async with platform.session() as session:
            await validation.request_validation(session, task_id)
        await validation.enqueue_validation(platform, task_id)
        return True
    except Exception:  # noqa: BLE001 - saving the task succeeded; validation can be requested again
        return False


@router.get("/tasks", summary="Tasks with filters, sorting and paging")
async def list_tasks(
    q: str | None = Query(None, max_length=200),
    gym_id: str | None = None,
    difficulty: str | None = None,
    category: str | None = None,
    benchmark: str | None = None,
    validation_status: str | None = None,
    source: str | None = None,
    tag: str | None = None,
    model_id: str | None = None,
    run_status: str | None = None,
    include_archived: bool = False,
    sort: str = "updated",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        found = await service.list_tasks(
            session, q=q, gym_id=gym_id, difficulty=difficulty, category=category, benchmark=benchmark, validation_status=validation_status,
            source=source, tag=tag, model_id=model_id, run_status=run_status, include_archived=include_archived, sort=sort, page=page, page_size=page_size,
        )
        last = await service.last_runs(session, [row.id for row in found.items])
        reviewed = await reviews.last_reviews(platform, session, list(found.items))
        return found.to_dict(lambda row: {**service.serialize(platform, row, full=False, last_run=last.get(row.id)), "last_review": reviewed.get(row.id)})


@router.get("/tasks/facets", summary="Distinct categories, benchmarks, tags… for the filter controls")
async def task_facets(_: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await service.facets(session)


@router.post("/tasks", status_code=201, summary="Create a task")
async def create_task(body: TaskBody, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await service.create_task(platform, session, body.definition, actor, default_model_id=body.default_model_id)
        await log_action(session, request, "task.created", actor=actor, target_type="task", target_id=row.id, detail={"name": row.name, "gym_id": row.gym_id})
        data = service.serialize(platform, row)
    if body.validate_now:
        data["validation_queued"] = await _queue_validation(platform, row.id)
    return data


@router.post("/tasks/preview", summary="The exact system message, user prompt and tool list an agent would receive")
async def preview_task(body: DefinitionBody, _: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await service.preview_instructions(platform, session, body.definition)


@router.post("/tasks/test-verifiers", summary="Dry-run the verifiers against the initial state, or against an environment instance's current state")
async def test_verifiers(body: VerifierTestBody, _: User = Depends(limited("validate")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await service.test_verifiers(platform, session, body.definition, instance_id=body.instance_id)


@router.post("/tasks/workbench", summary="Make or start again the private working copy a task is built on")
async def start_workbench(body: WorkbenchBody, actor: User = Depends(limited("workbench")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await workbench.start(platform, session, actor, body.definition, instance_id=body.instance_id, with_solution=body.with_solution)


@router.post("/tasks/workbench/verifiers", summary="Run the verifiers of an unsaved task before and after its golden solution")
async def try_verifiers(body: VerifierTrialBody, _: User = Depends(limited("workbench")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await workbench.try_verifiers(platform, session, body.definition, verifier_ids=body.verifier_ids, instance_id=body.instance_id)


@router.post("/tasks/workbench/suggestion", summary="Verifiers that describe the changes the golden solution makes")
async def suggest_verifiers(body: DefinitionBody, _: User = Depends(limited("workbench")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await workbench.suggest(platform, session, body.definition)


@router.post("/tasks/workbench/check", summary="Validate a task without saving it")
async def check_task(body: DefinitionBody, _: User = Depends(limited("validate")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await workbench.check(platform, session, body.definition)


@router.get("/tasks/{task_id}", summary="One task with its definition and validation report")
async def get_task(task_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await service.get_task(session, task_id)
        last = await service.last_runs(session, [row.id])
        reviewed = await reviews.last_reviews(platform, session, [row])
        return {**service.serialize(platform, row, last_run=last.get(row.id)), "last_review": reviewed.get(row.id)}


@router.get("/tasks/{task_id}/export", summary="Download the task definition as JSON")
async def export_task(
    task_id: str,
    proof: bool = Query(False, description="Add what validation saw: every golden-solution call with the tool's output, and the verdict."),
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> Response:
    async with platform.session() as session:
        row = await service.get_task(session, task_id)
        document = service.export_with_proof(platform, row) if proof else service.definition_of(row).model_dump(mode="json")
    safe = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in row.id)[:120]
    name = f"{safe}.task-with-proof.json" if proof else f"{safe}.task.json"
    return Response(json.dumps(document, indent=2), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.put("/tasks/{task_id}", summary="Update a task (changing the definition makes its validation stale)")
async def update_task(task_id: str, body: TaskBody, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row, changed = await service.update_task(
            platform, session, task_id, body.definition, default_model_id=body.default_model_id, set_model="default_model_id" in body.model_fields_set
        )
        await log_action(session, request, "task.updated", actor=actor, target_type="task", target_id=row.id, detail={"definition_changed": changed})
        data = service.serialize(platform, row)
    data["definition_changed"] = changed
    if body.validate_now:
        data["validation_queued"] = await _queue_validation(platform, row.id)
    return data


@router.delete("/tasks/{task_id}", summary="Delete a task (archived instead when runs reference it)")
async def delete_task(task_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row, archived = await service.delete_task(session, task_id)
        await log_action(session, request, "task.archived" if archived else "task.deleted", actor=actor, target_type="task", target_id=task_id, detail={"name": row.name})
    return {"ok": True, "archived": archived}


@router.post("/tasks/{task_id}/duplicate", status_code=201, summary="Duplicate a task")
async def duplicate_task(task_id: str, body: DuplicateBody | None = None, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await service.duplicate_task(session, task_id, actor, name=body.name if body else None)
        return service.serialize(platform, row)


@router.post("/tasks/{task_id}/validate", status_code=202, summary="Queue oracle validation (spec §10)")
async def validate_task(task_id: str, _: User = Depends(limited("validate")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await validation.request_validation(session, task_id)
        data = service.serialize(platform, row)
    try:
        await validation.enqueue_validation(platform, task_id)
    except Exception as exc:  # noqa: BLE001
        raise Unavailable("The job queue is not reachable, so validation could not be started.") from exc
    return data
