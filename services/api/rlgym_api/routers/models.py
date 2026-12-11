"""Model registry (spec §6, §15) and system-message templates."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.errors import Forbidden
from rlgym_platform.model_mgmt import service
from rlgym_platform.models import ModelEntry, User
from rlgym_platform.task_mgmt import templates

from ..deps import get_platform, limited, log_action, researcher, viewer

router = APIRouter()


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelBody(Payload):
    """Fields of a model. On update only the fields that are sent change; `api_key: ""` removes the stored key."""

    display_name: str | None = Field(None, max_length=160)
    provider: str | None = None
    model_identifier: str | None = Field(None, max_length=200)
    endpoint: str | None = Field(None, max_length=500)
    #: Write-only. Never returned by the API.
    api_key: str | None = Field(None, max_length=4096)
    context_window: int | None = None
    temperature: float | None = None
    max_output_tokens: int | None = None
    timeout_seconds: float | None = None
    extra_params: dict[str, Any] | None = None
    price_input_per_million: float | None = None
    price_output_per_million: float | None = None
    tool_mode: str | None = None
    enabled: bool | None = None


class DraftBody(ModelBody):
    #: When testing an edit of an existing model, its id (a blank key then falls back to the stored one).
    id: str | None = None


class TemplateBody(Payload):
    name: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=50_000)
    description: str = Field("", max_length=1000)


def _may_change(actor: User, entry: ModelEntry) -> None:
    if actor.role != "admin" and entry.created_by != actor.id:
        raise Forbidden("Only the person who added this model, or an administrator, can change or delete it.")


# --------------------------------------------------------------------------- models
@router.get("/models", tags=["models"], summary="Registered models (credentials are never returned)")
async def list_models(include_disabled: bool = True, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        entries = await service.list_models(session, include_disabled=include_disabled)
        return {"items": [service.serialize(entry) for entry in entries], "providers": service.PROVIDER_INFO, "tool_modes": list(service.TOOL_MODES)}


@router.post("/models", tags=["models"], status_code=201, summary="Register a model")
async def create_model(body: ModelBody, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        entry = await service.create_model(session, platform.box, body.model_dump(exclude_unset=True), actor)
        await log_action(
            session, request, "model.created", actor=actor, target_type="model", target_id=entry.id,
            detail={"display_name": entry.display_name, "provider": entry.provider, "has_api_key": entry.api_key_encrypted is not None},
        )
        return service.serialize(entry)


@router.get("/models/ollama/local", tags=["models"], summary="Models available on the local Ollama server")
async def local_ollama_models(endpoint: str | None = Query(None, max_length=500), _: User = Depends(limited("model-test")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    return await service.list_local_ollama_models(platform, endpoint)


@router.post("/models/test", tags=["models"], summary="Test a model configuration before saving it (one real provider call)")
async def test_draft(body: DraftBody, _: User = Depends(limited("model-test")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    data = body.model_dump(exclude_unset=True)
    existing = None
    if body.id:
        async with platform.session() as session:
            existing = await service.get_model(session, body.id)
    status = await service.test_connection(service.config_from_draft(platform, data, existing))
    return status.model_dump(mode="json")


@router.get("/models/{model_id}", tags=["models"], summary="One model")
async def get_model(model_id: str, _: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return service.serialize(await service.get_model(session, model_id))


@router.patch("/models/{model_id}", tags=["models"], summary="Update a model")
async def update_model(model_id: str, body: ModelBody, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    data = body.model_dump(exclude_unset=True)
    async with platform.session() as session:
        _may_change(actor, await service.get_model(session, model_id))
        entry, credential_changed = await service.update_model(session, platform.box, model_id, data)
        await log_action(
            session, request, "model.credential_changed" if credential_changed else "model.updated", actor=actor, target_type="model", target_id=entry.id,
            detail={"display_name": entry.display_name, "fields": sorted(key for key in data if key != "api_key"), "has_api_key": entry.api_key_encrypted is not None},
        )
        return service.serialize(entry)


@router.delete("/models/{model_id}", tags=["models"], summary="Delete a model (past runs keep their frozen model configuration)")
async def delete_model(model_id: str, request: Request, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, bool]:
    async with platform.session() as session:
        _may_change(actor, await service.get_model(session, model_id))
        entry = await service.delete_model(session, model_id)
        await log_action(session, request, "model.deleted", actor=actor, target_type="model", target_id=model_id, detail={"display_name": entry.display_name, "provider": entry.provider})
    return {"ok": True}


@router.post("/models/{model_id}/test", tags=["models"], summary="Test connection (one real provider call; the result is stored)")
async def test_model(model_id: str, _: User = Depends(limited("model-test")), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        entry = await service.get_model(session, model_id)
        config = service.to_model_config(platform, entry)
    status = await service.test_connection(config)
    async with platform.session() as session:
        entry = await service.get_model(session, model_id)
        await service.record_test(session, entry, status)
        return {**status.model_dump(mode="json"), "model": service.serialize(entry)}


# --------------------------------------------------------------------------- system-message templates
@router.get("/templates", tags=["tasks"], summary="System-message templates")
async def list_templates(_: User = Depends(viewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": [templates.serialize(row) for row in await templates.list_templates(session)]}


@router.post("/templates", tags=["tasks"], status_code=201, summary="Create a system-message template")
async def create_template(body: TemplateBody, actor: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return templates.serialize(await templates.create_template(session, name=body.name, content=body.content, description=body.description, actor=actor))


@router.put("/templates/{template_id}", tags=["tasks"], summary="Update a system-message template")
async def update_template(template_id: str, body: TemplateBody, _: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return templates.serialize(await templates.update_template(session, template_id, name=body.name, content=body.content, description=body.description))


@router.delete("/templates/{template_id}", tags=["tasks"], summary="Delete a system-message template")
async def delete_template(template_id: str, _: User = Depends(researcher), platform: PlatformContext = Depends(get_platform)) -> dict[str, bool]:
    async with platform.session() as session:
        await templates.delete_template(session, template_id)
    return {"ok": True}
