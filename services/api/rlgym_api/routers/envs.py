"""The environment contract over HTTP (spec §3) — also what the Tool Explorer and oracle recording use.

    POST /envs                      create an isolated instance and reset it
    POST /envs/{id}/reset           reset(seed, initial_state, episode_config) → observation
    POST /envs/{id}/step            step(action) → StepResult
    POST /envs/{id}/close           close()
    POST /envs/{id}/snapshot        state_snapshot() → SnapshotRef

This router is mounted twice: under ``/api`` and at the root.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.db_mgmt import instances, snapshots
from rlgym_platform.models import User

from ..deps import get_platform, limited, log_action, researcher, viewer

router = APIRouter(tags=["environments"])


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateBody(Payload):
    gym_id: str | None = None
    version: str | None = None
    label: str = Field("", max_length=160)
    kind: str = "api"
    seed: int | None = None
    initial_state: dict[str, Any] | None = None
    episode_config: dict[str, Any] | None = None
    #: Attach a task: its initial state, principal, tool policy and verifiers apply (the episode is scored).
    task_id: str | None = None


class ResetBody(Payload):
    seed: int | None = None
    initial_state: dict[str, Any] | None = None
    episode_config: dict[str, Any] | None = None


class SnapshotBody(Payload):
    label: str | None = Field(None, max_length=160)


@router.post("/envs", status_code=201, summary="Create an environment instance (isolated database copy) and reset it")
async def create_env(body: CreateBody, actor: User = Depends(limited("env-create")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await instances.create_instance(platform, session, actor, **body.model_dump())


@router.get("/envs", summary="List environment instances")
async def list_envs(
    kind: str | None = None,
    gym_id: str | None = None,
    include_runs: bool = False,
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        rows = await instances.list_instances(session, kind=kind, gym_id=gym_id, include_runs=include_runs)
        return {"items": [instances.serialize(row) for row in rows]}


@router.get("/envs/{instance_id}", summary="Instance and episode status")
async def get_env(instance_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await instances.instance_detail(platform, session, instance_id)


@router.post("/envs/{instance_id}/reset", summary="reset(seed, initial_state, episode_config) → observation")
async def reset_env(instance_id: str, body: ResetBody | None = None, _: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    body = body or ResetBody()
    async with platform.session() as session:
        return await instances.reset_instance(platform, session, instance_id, seed=body.seed, initial_state=body.initial_state, episode_config=body.episode_config)


@router.post("/envs/{instance_id}/step", summary="step(action) → StepResult")
async def step_env(
    instance_id: str,
    action: dict[str, Any] = Body(..., examples=[{"tool_name": "search_tickets", "arguments": {"status": "open"}}]),
    _: User = Depends(researcher),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await instances.step_instance(platform, session, instance_id, action.get("action", action) if isinstance(action.get("action"), dict) else action)


@router.post("/envs/{instance_id}/tools/{tool_name}", summary="Call one tool of the gym (the generated per-tool HTTP API)")
async def call_tool(
    instance_id: str,
    tool_name: str,
    arguments: dict[str, Any] = Body(default_factory=dict, examples=[{"ticket_id": "T-1107"}]),
    _: User = Depends(researcher),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    """Same pipeline as an agent's tool call (validation, permissions, limits, logging): shorthand for
    ``step({"tool_name": ..., "arguments": ...})``."""
    async with platform.session() as session:
        return await instances.step_instance(platform, session, instance_id, {"tool_name": tool_name, "arguments": arguments})


@router.get("/envs/{instance_id}/tools/{tool_name}/samples", summary="Ready-made arguments for a tool, tried on the instance's current state")
async def env_tool_samples(instance_id: str, tool_name: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    """The first sample is the one to start from. ``works`` says whether the call succeeds as it stands: it was
    made on this database and undone, so nothing is changed or recorded."""
    async with platform.session() as session:
        return await instances.instance_tool_samples(platform, session, instance_id, tool_name)


@router.post("/envs/{instance_id}/close", summary="close() — ends the episode; the instance stays inspectable")
async def close_env(instance_id: str, _: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await instances.close_instance(platform, session, instance_id)


@router.delete("/envs/{instance_id}", summary="Delete the instance and its database copy")
async def delete_env(instance_id: str, _: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, bool]:
    async with platform.session() as session:
        await instances.delete_instance(platform, session, instance_id)
    return {"ok": True}


@router.get("/envs/{instance_id}/trajectory", summary="Recorded steps, also in oracle-solution form")
async def env_trajectory(instance_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await instances.instance_trajectory(platform, session, instance_id)


@router.get("/envs/{instance_id}/state", summary="Browse the instance's current database state")
async def env_state(
    instance_id: str,
    table: str | None = None,
    view: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    only_changed: bool = False,
    _: User = Depends(viewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await instances.instance_state(platform, session, instance_id, table=table, view_id=view, page=page, page_size=page_size, only_changed=only_changed)


@router.get("/envs/{instance_id}/diff", summary="Row-level diff between the initial and the current state")
async def env_diff(instance_id: str, max_rows: int = Query(500, ge=1, le=5000), _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await instances.instance_diff(platform, session, instance_id, max_rows=max_rows)


@router.post("/envs/{instance_id}/snapshot", summary="state_snapshot() → content-addressed SnapshotRef")
async def env_state_snapshot(instance_id: str, _: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await instances.instance_snapshot(platform, session, instance_id)


@router.post("/envs/{instance_id}/snapshots", status_code=201, summary="Save the current state as a named snapshot")
async def save_env_snapshot(instance_id: str, request: Request, body: SnapshotBody | None = None, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await snapshots.snapshot_instance(platform, session, actor, instance_id, (body.label if body else None))
        await log_action(session, request, "snapshot.created", actor=actor, target_type="snapshot", target_id=row.id, detail={"source": "instance", "instance_id": instance_id})
        return snapshots.serialize(platform, row)
