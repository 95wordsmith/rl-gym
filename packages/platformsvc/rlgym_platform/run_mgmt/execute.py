"""Execution of one run inside a worker process (spec §7).

The API never calls this directly: it enqueues the ``execute_run`` job. The only in-process path is the
test-only inline queue (D-05).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from rlgym_agent import EpisodeRunner
from rlgym_core import (
    ModelConfig,
    ModelPricing,
    RunOutcome,
    StepType,
    TaskDefinition,
    TerminationReason,
    TrajectoryStep,
    utcnow,
)
from rlgym_core.trajectory import ModelConfigSnapshot, RunConfigSnapshot
from rlgym_envruntime import EpisodeConfigError, GymPackageError, UntrustedPackageError
from rlgym_evaluation import make_task_evaluator
from rlgym_providers import ModelAdapter, ModelError, ScriptedAdapter, fit_to_tools
from sqlalchemy import update

from ..context import PlatformContext
from ..errors import DomainError
from ..events import batch_channel, run_channel
from ..gym_mgmt.service import resolve_package
from ..jobs import job
from ..logging_setup import run_id_var
from ..model_mgmt.service import KEYLESS_PROVIDERS
from ..models import EnvInstance, ModelEntry, Run, Snapshot
from ..security import redact_text
from .service import refresh_batch_progress
from .sink import DbEventSink, DbRunControl

logger = logging.getLogger("rlgym.platform.runs")


class RunSetupError(Exception):
    """The run could not be started (configuration problem, not a model or gym failure)."""


def instance_id_for(run_id: str) -> str:
    return f"run_{run_id}"


def model_config_from_snapshot(platform: PlatformContext, snapshot: ModelConfigSnapshot, entry: ModelEntry | None) -> ModelConfig:
    """Runtime model config: parameters from the frozen snapshot, credential from the model registry."""
    api_key = None
    if entry is not None and entry.api_key_encrypted:
        api_key = platform.box.decrypt(entry.api_key_encrypted)
    if api_key is None and snapshot.provider not in KEYLESS_PROVIDERS:
        raise RunSetupError(
            f"No API key is stored for model {snapshot.display_name!r} ({snapshot.provider}). Add one on the Models page."
        )
    return ModelConfig(
        id=snapshot.model_ref,
        display_name=snapshot.display_name,
        provider=snapshot.provider,  # type: ignore[arg-type]
        model_identifier=snapshot.model_id,
        endpoint=snapshot.endpoint,
        api_key=api_key,
        context_window=snapshot.context_window,
        temperature=snapshot.temperature,
        max_output_tokens=snapshot.max_output_tokens,
        timeout_seconds=snapshot.timeout_seconds or 120.0,
        extra_params=dict(snapshot.extra_params),
        pricing=ModelPricing(input_per_million=snapshot.price_input_per_million, output_per_million=snapshot.price_output_per_million),
        tool_mode=snapshot.tool_mode,  # type: ignore[arg-type]
    )


async def build_adapter(config: ModelConfig, task: TaskDefinition) -> ModelAdapter:
    if config.is_scripted:
        script = [action.model_dump() for action in task.oracle_solution or []]
        if not script:
            raise RunSetupError("The scripted testing provider replays a task's oracle solution, and this task has none.")
        return ScriptedAdapter(config, script)
    from rlgym_providers.factory import resolve_adapter

    return await resolve_adapter(config)


def status_for(outcome: RunOutcome) -> str:
    reason = outcome.termination_reason
    if reason == TerminationReason.cancelled:
        return "cancelled"
    if reason == TerminationReason.error:
        return "error"
    if reason == TerminationReason.timeout:
        return "timed_out"
    return "succeeded" if outcome.success else "failed"


async def _finalize(
    platform: PlatformContext,
    run_id: str,
    outcome: RunOutcome,
    *,
    evaluation: dict[str, Any] | None,
    resolved_model: str | None,
    instance_id: str | None,
) -> str:
    status = status_for(outcome)
    async with platform.session() as session:
        run = await session.get(Run, run_id)
        if run is None:
            return status
        config = dict(run.config_snapshot)
        if resolved_model:
            config["model"] = {**config.get("model", {}), "resolved_version": resolved_model}
            run.config_snapshot = config
        run.status = status
        run.outcome = outcome.model_dump(mode="json")
        run.evaluation = evaluation
        run.termination_reason = outcome.termination_reason.value
        run.success = outcome.success
        run.terminal_reward = outcome.terminal_reward
        run.shaped_reward = outcome.shaped_reward
        run.steps = outcome.steps
        run.tool_calls = outcome.tool_calls
        run.tokens_in = outcome.tokens_in
        run.tokens_out = outcome.tokens_out
        run.estimated_cost = outcome.estimated_cost
        run.duration_ms = outcome.duration_ms
        run.error = outcome.error
        run.final_state_hash = outcome.final_state_hash
        run.initial_state_hash = outcome.initial_state_hash or run.initial_state_hash
        run.finished_at = utcnow()
        run.heartbeat_at = run.finished_at
        if outcome.final_state_hash:
            session.add(
                Snapshot(
                    snapshot_hash=outcome.final_state_hash,
                    gym_id=run.gym_id,
                    gym_version=run.gym_version,
                    label=f"Final state of run {run.id}",
                    source="run_final",
                    run_id=run.id,
                    size_bytes=_snapshot_size(platform, outcome.final_state_hash),
                    created_by=run.created_by,
                )
            )
        if instance_id:
            await session.execute(update(EnvInstance).where(EnvInstance.id == instance_id).values(status="finished", last_used_at=utcnow()))
        batch_id = run.batch_id
        if batch_id:
            await session.flush()
            await refresh_batch_progress(session, batch_id)
    await platform.bus.publish(run_channel(run_id), {"status": status})
    if batch_id:
        await platform.bus.publish(batch_channel(batch_id), {"run_id": run_id})
    return status


def _snapshot_size(platform: PlatformContext, snapshot_hash: str) -> int | None:
    try:
        return platform.envs.store.size(snapshot_hash)
    except Exception:  # noqa: BLE001
        return None


@job("execute_run")
async def execute_run(platform: PlatformContext, run_id: str) -> str | None:
    """Run one queued run to completion. Returns the final status, or ``None`` when there was nothing to do."""
    token = run_id_var.set(run_id)
    try:
        async with run_slots(platform):
            return await _execute(platform, run_id)
    finally:
        run_id_var.reset(token)


def run_slots(platform: PlatformContext) -> asyncio.Semaphore:
    """Per-process limit on concurrently executing runs (spec §5 "Concurrency", default 4).

    Single runs and the runs of a batch share it, so a batch can never push a worker past its limit.
    """
    slots = platform.extras.get("run_slots")
    if slots is None:
        slots = platform.extras["run_slots"] = asyncio.Semaphore(platform.settings.worker_concurrency)
    return slots


async def _execute(platform: PlatformContext, run_id: str) -> str | None:
    # ---- 1. claim the run and load its frozen configuration
    setup_error: str | None = None
    model_config: ModelConfig | None = None
    async with platform.session() as session:
        run = await session.get(Run, run_id)
        if run is None or run.status != "queued":
            # Finished, cancelled while queued, or already claimed (a redelivered job must not run twice).
            return None
        run.status = "running"
        run.started_at = utcnow()
        run.heartbeat_at = run.started_at
        snapshot = RunConfigSnapshot.model_validate(run.config_snapshot)
        entry = await session.get(ModelEntry, snapshot.model.model_ref) if snapshot.model.model_ref else None
        try:
            model_config = model_config_from_snapshot(platform, snapshot.model, entry)
        except (RunSetupError, DomainError) as exc:
            setup_error = str(exc)
        except Exception as exc:  # noqa: BLE001 - e.g. the encryption key changed
            setup_error = f"{type(exc).__name__}: {exc}"
    await platform.bus.publish(run_channel(run_id), {"status": "running"})

    secrets = (model_config.api_key,) if model_config and model_config.api_key else ()
    sink = DbEventSink(platform, run_id, secrets=secrets)
    instance_id = instance_id_for(run_id)
    env = None
    adapter: ModelAdapter | None = None
    runner: EpisodeRunner | None = None
    outcome: RunOutcome | None = None
    logger.info("run started", extra={"gym": snapshot.gym.id, "model": f"{snapshot.model.provider}/{snapshot.model.model_id}"})

    async def fail(kind: str, message: str) -> RunOutcome:
        message = redact_text(message, secrets)
        await sink.emit(
            TrajectoryStep(step=runner.turn if runner else 0, timestamp=utcnow(), type=StepType.error, content=message, status="fatal", data={"kind": kind})
        )
        partial = runner._outcome(TerminationReason.error, None, error={"kind": kind, "message": message}) if runner else None  # noqa: SLF001
        return partial or RunOutcome(termination_reason=TerminationReason.error, error={"kind": kind, "message": message})

    try:
        if setup_error is not None or model_config is None:
            outcome = await fail("setup_error", setup_error or "The model configuration could not be loaded.")
        else:
            try:
                # ---- 2. environment + adapter
                task = TaskDefinition.model_validate(snapshot.task)
                package = resolve_package(platform, snapshot.gym.id, snapshot.gym.version)
                if package.package_hash != snapshot.gym.package_hash:
                    raise RunSetupError(
                        f"Gym {package.ref} changed after this run's configuration was frozen (package hash differs)."
                    )
                adapter = await build_adapter(model_config, task)
                evaluator = make_task_evaluator(task, python_runner=platform.python_runner)
                env = await asyncio.to_thread(
                    platform.envs.create, package.id, package.version, instance_id=instance_id, kind="run", label=snapshot.task.get("name"), evaluator=evaluator
                )
                runner = EpisodeRunner(
                    env=env, adapter=adapter, task=task, model=model_config, sink=sink, control=DbRunControl(platform, run_id)
                )
                # ---- 3. reset, assemble instructions, complete the frozen config
                prepared = await runner.prepare()
                # A provider may accept fewer tool definitions than the gym offers (OpenAI: 128).
                adapter = runner.adapter = fit_to_tools(adapter, len(prepared.tool_specs))
                async with platform.session() as session:
                    run = await session.get(Run, run_id)
                    assert run is not None
                    config = dict(run.config_snapshot)
                    config["system_message_assembled"] = prepared.system_message
                    config["tools_exposed"] = [spec.model_dump() for spec in prepared.tool_specs]
                    config["initial_state_hash"] = prepared.initial_state_hash
                    config["principal"] = prepared.principal
                    config["model"] = {
                        **config["model"],
                        "effective_tool_mode": getattr(adapter, "effective_tool_mode", "native"),
                        "tool_mode_note": getattr(adapter, "tool_mode_note", None),
                    }
                    run.config_snapshot = config
                    run.initial_state_hash = prepared.initial_state_hash
                    run.env_instance_id = instance_id
                    session.add(
                        EnvInstance(
                            id=instance_id,
                            gym_id=package.id,
                            gym_version=package.version,
                            kind="run",
                            label=f"Run {run_id}",
                            run_id=run_id,
                            task_id=run.task_id,
                            created_by=run.created_by,
                        )
                    )
                # ---- 4. the episode
                outcome = await runner.run()
            except (RunSetupError, EpisodeConfigError, GymPackageError, UntrustedPackageError, DomainError) as exc:
                outcome = await fail("setup_error", str(exc))
            except ModelError as exc:
                outcome = await fail("model_error", f"Model provider error: {exc}")
            except asyncio.CancelledError:
                # Worker shutdown or job timeout: record it, then let the cancellation propagate.
                outcome = await asyncio.shield(fail("worker_interrupted", "The worker executing this run was stopped."))
                raise
            except Exception as exc:  # noqa: BLE001 - never leave a run stuck in "running"
                logger.exception("run crashed")
                outcome = await fail("internal_error", f"Unexpected error while executing the run: {type(exc).__name__}: {exc}")
    finally:
        if adapter is not None:
            try:
                await adapter.aclose()
            except Exception:  # noqa: BLE001
                logger.warning("closing the model adapter failed", exc_info=True)
        if env is not None:
            try:
                # A crash can leave the episode open; close it so the instance is not left "active".
                await asyncio.to_thread(env.close)
            except Exception:  # noqa: BLE001
                logger.warning("closing the environment failed", exc_info=True)
        if outcome is not None:
            status = await asyncio.shield(
                _finalize(
                    platform,
                    run_id,
                    outcome,
                    evaluation=runner.evaluation_report if runner else None,
                    resolved_model=runner.resolved_model if runner else None,
                    instance_id=instance_id if env is not None else None,
                )
            )
            logger.info(
                "run finished",
                extra={"status": status, "termination": outcome.termination_reason.value, "success": outcome.success, "steps": outcome.steps},
            )
    return status_for(outcome) if outcome is not None else None
