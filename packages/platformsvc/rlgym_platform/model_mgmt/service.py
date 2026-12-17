"""Model registry. API keys are encrypted at rest, masked in every response and never logged."""

from __future__ import annotations

import ipaddress
from datetime import UTC, datetime
from typing import Any, get_args
from urllib.parse import urlsplit

from pydantic import ValidationError
from rlgym_core import ConnectionStatus, ModelConfig, ModelPricing
from rlgym_core.llm import ProviderName, ToolMode
from rlgym_core.trajectory import ModelConfigSnapshot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..errors import Conflict, Invalid, NotFound
from ..models import ModelEntry, User
from ..security import SecretBox, mask_secret, redact_text, secret_hint

PROVIDERS: tuple[str, ...] = get_args(ProviderName)
TOOL_MODES: tuple[str, ...] = get_args(ToolMode)
SCRIPTED_MODEL_NAME = "Scripted oracle replay (testing only)"
KEYLESS_PROVIDERS = ("ollama", "scripted", "openai_compatible")
#: A local model without a context size of its own would be loaded with the largest one it supports, which can
#: take all the memory of the machine. Chats and reviews then use this one.
LOCAL_CONTEXT_WINDOW = 16_384
#: Cloud metadata endpoints must never be reachable through a user-supplied model endpoint.
_BLOCKED_HOSTS = {"169.254.169.254", "metadata.google.internal", "100.100.100.200", "fd00:ec2::254"}

PROVIDER_INFO: list[dict[str, Any]] = [
    {"id": "ollama", "label": "Ollama (local)", "needs_key": False, "needs_endpoint": False, "default_endpoint": "http://localhost:11434"},
    {"id": "openai", "label": "OpenAI", "needs_key": True, "needs_endpoint": False, "default_endpoint": "https://api.openai.com/v1"},
    {"id": "anthropic", "label": "Anthropic", "needs_key": True, "needs_endpoint": False, "default_endpoint": "https://api.anthropic.com"},
    {"id": "gemini", "label": "Google Gemini", "needs_key": True, "needs_endpoint": False, "default_endpoint": "https://generativelanguage.googleapis.com/v1beta"},
    {"id": "openai_compatible", "label": "OpenAI-compatible endpoint", "needs_key": False, "needs_endpoint": True, "default_endpoint": None},
    {"id": "scripted", "label": "Scripted (testing only)", "needs_key": False, "needs_endpoint": False, "default_endpoint": None, "testing_only": True},
]


def check_endpoint(endpoint: str | None) -> str | None:
    if endpoint is None or not endpoint.strip():
        return None
    endpoint = endpoint.strip().rstrip("/")
    parts = urlsplit(endpoint)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Invalid("The endpoint must be an http(s) URL.", details={"field": "endpoint"})
    if parts.username or parts.password:
        raise Invalid("Do not put credentials in the endpoint URL; use the API key field.", details={"field": "endpoint"})
    host = parts.hostname.lower()
    blocked = host in _BLOCKED_HOSTS
    try:
        blocked = blocked or ipaddress.ip_address(host).is_link_local
    except ValueError:
        pass
    if blocked:
        raise Invalid("This endpoint address is not allowed.", details={"field": "endpoint"})
    return endpoint


def _clean(data: dict[str, Any], *, partial: bool) -> dict[str, Any]:
    """Validate user input for create/update; returns column values (without the API key)."""
    out: dict[str, Any] = {}

    def has(key: str) -> bool:
        return key in data and (data[key] is not None or partial)

    if not partial or "display_name" in data:
        name = str(data.get("display_name") or "").strip()
        if not name:
            raise Invalid("A display name is required.", details={"field": "display_name"})
        out["display_name"] = name[:160]
    if not partial or "provider" in data:
        provider = data.get("provider")
        if provider not in PROVIDERS:
            raise Invalid(f"provider must be one of {', '.join(PROVIDERS)}", details={"field": "provider"})
        out["provider"] = provider
    if not partial or "model_identifier" in data:
        identifier = str(data.get("model_identifier") or "").strip()
        if not identifier:
            raise Invalid("A model identifier is required.", details={"field": "model_identifier"})
        out["model_identifier"] = identifier[:200]
    if "endpoint" in data:
        out["endpoint"] = check_endpoint(data.get("endpoint"))
    for key, low, high in (("context_window", 1, 100_000_000), ("max_output_tokens", 1, 10_000_000)):
        if has(key):
            value = data[key]
            if value is not None and (not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high):
                raise Invalid(f"{key} must be a positive whole number.", details={"field": key})
            out[key] = value
    if has("temperature"):
        value = data["temperature"]
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 2):
            raise Invalid("temperature must be between 0 and 2.", details={"field": "temperature"})
        out["temperature"] = None if value is None else float(value)
    if has("timeout_seconds") and data["timeout_seconds"] is not None:
        value = data["timeout_seconds"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 1 <= value <= 3600:
            raise Invalid("timeout_seconds must be between 1 and 3600.", details={"field": "timeout_seconds"})
        out["timeout_seconds"] = float(value)
    if has("extra_params"):
        value = data["extra_params"] or {}
        if not isinstance(value, dict):
            raise Invalid("extra_params must be a JSON object.", details={"field": "extra_params"})
        out["extra_params"] = value
    for key in ("price_input_per_million", "price_output_per_million"):
        if has(key) and data[key] is not None:
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise Invalid(f"{key} must be zero or positive.", details={"field": key})
            out[key] = float(value)
    if has("tool_mode") and data["tool_mode"] is not None:
        if data["tool_mode"] not in TOOL_MODES:
            raise Invalid(f"tool_mode must be one of {', '.join(TOOL_MODES)}", details={"field": "tool_mode"})
        out["tool_mode"] = data["tool_mode"]
    if has("enabled") and data["enabled"] is not None:
        out["enabled"] = bool(data["enabled"])
    return out


def _apply_key(entry: ModelEntry, box: SecretBox, api_key: str | None) -> bool:
    """``None`` keeps the stored key, ``""`` removes it, anything else replaces it. Returns whether it changed."""
    if api_key is None:
        return False
    api_key = api_key.strip()
    if not api_key:
        changed = entry.api_key_encrypted is not None
        entry.api_key_encrypted = None
        entry.api_key_hint = None
        return changed
    entry.api_key_encrypted = box.encrypt(api_key)
    entry.api_key_hint = secret_hint(api_key)
    return True


REPOINT_MESSAGE = (
    "This model has a stored API key. Changing its provider or endpoint requires entering the key again "
    "(or removing it), so a saved key is never sent to a different server."
)


def _repointed(entry: ModelEntry, cleaned: dict[str, Any]) -> bool:
    """Whether ``cleaned`` moves the model to another provider or endpoint."""
    return ("provider" in cleaned and cleaned["provider"] != entry.provider) or ("endpoint" in cleaned and cleaned["endpoint"] != entry.endpoint)


def _check_complete(entry: ModelEntry) -> None:
    if entry.provider == "openai_compatible" and not entry.endpoint:
        raise Invalid("An endpoint URL is required for OpenAI-compatible providers.", details={"field": "endpoint"})


async def get_model(session: AsyncSession, model_id: str) -> ModelEntry:
    entry = await session.get(ModelEntry, model_id)
    if entry is None:
        raise NotFound(f"Model {model_id!r} was not found.")
    return entry


async def usable_model(session: AsyncSession, model_id: str) -> ModelEntry:
    """A model that can write something itself: for chats and reviews."""
    try:
        entry = await get_model(session, model_id)
    except NotFound:
        raise Invalid("This model no longer exists. Choose another one.", details={"field": "model_id"}) from None
    if entry.is_scripted:
        raise Invalid(
            "The scripted testing provider only replays golden solutions; it cannot write anything itself. Choose a real model.",
            details={"field": "model_id"},
        )
    if not entry.enabled:
        raise Invalid(f"Model {entry.display_name!r} is disabled.", details={"field": "model_id"})
    return entry


def default_context_window(entry: ModelEntry) -> int | None:
    return entry.context_window or (LOCAL_CONTEXT_WINDOW if entry.provider == "ollama" else None)


async def list_models(session: AsyncSession, *, include_disabled: bool = True) -> list[ModelEntry]:
    statement = select(ModelEntry).order_by(ModelEntry.is_scripted, ModelEntry.display_name, ModelEntry.id)
    if not include_disabled:
        statement = statement.where(ModelEntry.enabled.is_(True))
    return list((await session.scalars(statement)).all())


async def create_model(session: AsyncSession, box: SecretBox, data: dict[str, Any], actor: User | None) -> ModelEntry:
    values = _clean(data, partial=False)
    entry = ModelEntry(**values, created_by=actor.id if actor else None)
    entry.is_scripted = entry.provider == "scripted"
    _apply_key(entry, box, data.get("api_key"))
    _check_complete(entry)
    session.add(entry)
    await session.flush()
    return entry


async def update_model(session: AsyncSession, box: SecretBox, model_id: str, data: dict[str, Any]) -> tuple[ModelEntry, bool]:
    """Returns ``(entry, credential_changed)``."""
    entry = await get_model(session, model_id)
    if entry.is_scripted and data.get("provider") not in (None, "scripted"):
        raise Conflict("The scripted testing model cannot be turned into a real provider.")
    cleaned = _clean(data, partial=True)
    # A stored key must never follow the model to another host: re-pointing requires the key again.
    if entry.api_key_encrypted is not None and data.get("api_key") is None and _repointed(entry, cleaned):
        raise Invalid(REPOINT_MESSAGE, details={"field": "api_key"})
    for key, value in cleaned.items():
        setattr(entry, key, value)
    entry.is_scripted = entry.provider == "scripted"
    credential_changed = _apply_key(entry, box, data.get("api_key"))
    _check_complete(entry)
    # A changed endpoint, model or key invalidates the last connection test.
    if credential_changed or {"endpoint", "model_identifier", "provider"} & set(data):
        entry.last_test = None
    await session.flush()
    return entry, credential_changed


async def delete_model(session: AsyncSession, model_id: str) -> ModelEntry:
    entry = await get_model(session, model_id)
    await session.delete(entry)
    await session.flush()
    return entry


async def ensure_scripted_model(session: AsyncSession) -> ModelEntry:
    """The built-in testing provider that replays a task's oracle solution (spec §6)."""
    entry = await session.scalar(select(ModelEntry).where(ModelEntry.provider == "scripted").order_by(ModelEntry.created_at).limit(1))
    if entry is None:
        entry = ModelEntry(
            display_name=SCRIPTED_MODEL_NAME,
            provider="scripted",
            model_identifier="oracle-replay",
            is_scripted=True,
            tool_mode="native",
            timeout_seconds=30.0,
        )
        session.add(entry)
        await session.flush()
    return entry


# --------------------------------------------------------------------------- runtime config
def default_endpoint(platform: PlatformContext, provider: str) -> str | None:
    if provider == "ollama":
        return platform.settings.ollama_url
    return None


def to_model_config(platform: PlatformContext, entry: ModelEntry) -> ModelConfig:
    """Runtime configuration with the decrypted credential. Never serialise this to a client."""
    api_key = platform.box.decrypt(entry.api_key_encrypted) if entry.api_key_encrypted else None
    return ModelConfig(
        id=entry.id,
        display_name=entry.display_name,
        provider=entry.provider,  # type: ignore[arg-type]
        model_identifier=entry.model_identifier,
        endpoint=entry.endpoint or default_endpoint(platform, entry.provider),
        api_key=api_key,
        context_window=entry.context_window,
        temperature=entry.temperature,
        max_output_tokens=entry.max_output_tokens,
        timeout_seconds=entry.timeout_seconds,
        extra_params=dict(entry.extra_params or {}),
        pricing=ModelPricing(input_per_million=entry.price_input_per_million, output_per_million=entry.price_output_per_million),
        tool_mode=entry.tool_mode,  # type: ignore[arg-type]
    )


def config_from_draft(platform: PlatformContext, data: dict[str, Any], existing: ModelEntry | None = None) -> ModelConfig:
    """Config for "Test connection" before saving. A blank key falls back to the stored one when editing."""
    values = _clean(data, partial=False)
    api_key = (data.get("api_key") or "").strip() or None
    if api_key is None and existing is not None and existing.api_key_encrypted:
        if _repointed(existing, {"provider": values["provider"], "endpoint": values.get("endpoint")}):
            raise Invalid(REPOINT_MESSAGE, details={"field": "api_key"})
        api_key = platform.box.decrypt(existing.api_key_encrypted)
    try:
        return ModelConfig(
            id=existing.id if existing else None,
            display_name=values["display_name"],
            provider=values["provider"],
            model_identifier=values["model_identifier"],
            endpoint=values.get("endpoint") or default_endpoint(platform, values["provider"]),
            api_key=api_key,
            context_window=values.get("context_window"),
            temperature=values.get("temperature"),
            max_output_tokens=values.get("max_output_tokens"),
            timeout_seconds=values.get("timeout_seconds", 60.0),
            extra_params=values.get("extra_params", {}),
            tool_mode=values.get("tool_mode", "auto"),
        )
    except ValidationError as exc:
        raise Invalid("The model configuration is invalid.", details={"errors": exc.errors(include_url=False, include_input=False)}) from exc


def to_snapshot(entry: ModelEntry, *, endpoint: str | None = None) -> ModelConfigSnapshot:
    """Frozen, secret-free model configuration stored on a run (spec §4.6)."""
    return ModelConfigSnapshot(
        model_ref=entry.id,
        display_name=entry.display_name,
        provider=entry.provider,
        model_id=entry.model_identifier,
        endpoint=entry.endpoint or endpoint,
        temperature=entry.temperature,
        max_output_tokens=entry.max_output_tokens,
        timeout_seconds=entry.timeout_seconds,
        context_window=entry.context_window,
        extra_params=dict(entry.extra_params or {}),
        tool_mode=entry.tool_mode,
        price_input_per_million=entry.price_input_per_million,
        price_output_per_million=entry.price_output_per_million,
        is_scripted=entry.is_scripted,
    )


async def test_connection(config: ModelConfig) -> ConnectionStatus:
    """One minimal real call to the provider (latency + tool-calling support). Never raises."""
    if config.is_scripted:
        return ConnectionStatus(
            ok=True,
            latency_ms=0.0,
            message="Scripted testing provider: replays a task's oracle solution. No model is called.",
            native_tool_calling=True,
            details={"is_scripted": True},
        )
    secrets = (config.api_key,) if config.api_key else ()
    try:
        from rlgym_providers.factory import create_adapter
    except ImportError as exc:  # pragma: no cover - broken installation
        return ConnectionStatus(ok=False, message=f"Provider adapters are not installed: {exc}")
    try:
        adapter = create_adapter(config)
    except Exception as exc:  # noqa: BLE001 - configuration problems are reported, not raised
        return ConnectionStatus(ok=False, message=redact_text(str(exc), secrets))
    try:
        status = await adapter.test_connection()
    except Exception as exc:  # noqa: BLE001
        status = ConnectionStatus(ok=False, message=f"{type(exc).__name__}: {exc}")
    finally:
        await adapter.aclose()
    status.message = redact_text(status.message, secrets)
    return status


async def record_test(session: AsyncSession, entry: ModelEntry, status: ConnectionStatus) -> None:
    entry.last_test = {
        "ok": status.ok,
        "latency_ms": status.latency_ms,
        "message": status.message,
        "resolved_model": status.resolved_model,
        "native_tool_calling": status.native_tool_calling,
        "checked_at": datetime.now(UTC).isoformat(),
    }
    await session.flush()


async def list_local_ollama_models(platform: PlatformContext, endpoint: str | None = None) -> dict[str, Any]:
    """Models available on the local Ollama server. Reports unavailability instead of inventing a list."""
    endpoint = check_endpoint(endpoint) or platform.settings.ollama_url
    config = ModelConfig(display_name="ollama", provider="ollama", model_identifier="-", endpoint=endpoint, timeout_seconds=10)
    try:
        from rlgym_providers.factory import create_adapter

        adapter = create_adapter(config)
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "endpoint": endpoint, "models": [], "message": str(exc)}
    try:
        models = await adapter.list_models()  # type: ignore[attr-defined]
        return {"available": True, "endpoint": endpoint, "models": models, "message": ""}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "endpoint": endpoint, "models": [], "message": f"Ollama is not reachable at {endpoint}: {exc}"}
    finally:
        await adapter.aclose()


def serialize(entry: ModelEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "display_name": entry.display_name,
        "provider": entry.provider,
        "model_identifier": entry.model_identifier,
        "label": f"{entry.provider}/{entry.model_identifier}",
        "endpoint": entry.endpoint,
        "has_api_key": entry.api_key_encrypted is not None,
        "api_key_masked": mask_secret(entry.api_key_hint) if entry.api_key_encrypted else None,
        "context_window": entry.context_window,
        "temperature": entry.temperature,
        "max_output_tokens": entry.max_output_tokens,
        "timeout_seconds": entry.timeout_seconds,
        "extra_params": entry.extra_params,
        "price_input_per_million": entry.price_input_per_million,
        "price_output_per_million": entry.price_output_per_million,
        #: Only the creator or an administrator may change or delete the model (D-25).
        "created_by": entry.created_by,
        "tool_mode": entry.tool_mode,
        "is_scripted": entry.is_scripted,
        "enabled": entry.enabled,
        "last_test": entry.last_test,
        "created_at": entry.created_at,
        "updated_at": entry.updated_at,
    }
