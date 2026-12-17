"""Worker side of a review: the checks first, then the opinion of a model, then the verdict."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Awaitable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Any

from rlgym_agent import ControlSignal
from rlgym_core import Message, ModelConfig, SamplingParams, StateDiff, TaskDefinition
from rlgym_envruntime import EpisodeConfigError, GymPackageError, UntrustedPackageError
from rlgym_providers import ModelAdapter, ModelError, TransientModelError
from rlgym_providers.factory import resolve_adapter
from sqlalchemy import select, update

from ..context import PlatformContext
from ..db import utcnow
from ..errors import DomainError
from ..jobs import job
from ..model_mgmt.service import KEYLESS_PROVIDERS, default_context_window, to_model_config, usable_model
from ..models import Run, RunEvent, Task, TaskReview
from ..run_mgmt.execute import run_slots
from ..run_mgmt.sink import DbRunControl
from ..run_mgmt.state import run_diff
from ..security import redact_text
from .checks import examine
from .reviewer import Answer, AnswerProblem, budget, instructions, material, read_answer, send_back, tool_spec
from .service import conclude, present_version

logger = logging.getLogger("rlgym.platform.reviews")

#: A review whose worker has not reported for this long is considered lost.
STALE_SECONDS = 180.0
HEARTBEAT_SECONDS = 20.0
#: The model may correct an incomplete answer this often.
MAX_ANSWERS = 3
MAX_CALL_RETRIES = 3
MAX_MODEL_SECONDS = 900.0
#: Reading a whole task takes a local model longer than one step of a run.
MIN_CALL_TIMEOUT = 300.0


class _Cancelled(Exception):
    pass


class _Failed(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


@job("execute_review")
async def execute_review(platform: PlatformContext, review_id: str) -> str | None:
    """Carry out a queued review. Returns its final status, or ``None`` when there was nothing to do."""
    async with run_slots(platform):
        return await _execute(platform, review_id)


async def _execute(platform: PlatformContext, review_id: str) -> str | None:
    started = time.perf_counter()
    async with platform.session() as session:
        now = utcnow()
        claim = update(TaskReview).where(TaskReview.id == review_id, TaskReview.status == "queued").values(status="running", started_at=now, heartbeat_at=now, report={"stage": "checks"})
        result: Any = await session.execute(claim)
        if result.rowcount == 0:
            return None  # delivered twice, or stopped before it began

    values: dict[str, Any] = {}
    try:
        async with _heartbeat(platform, review_id):
            values = await _review(platform, review_id)
    except _Cancelled:
        values = {"status": "cancelled"}
    except _Failed as exc:
        values = _error(exc.kind, str(exc))
    except (DomainError, EpisodeConfigError, GymPackageError, UntrustedPackageError) as exc:
        values = _error("setup_error", str(exc))
    except asyncio.CancelledError:
        values = _error("worker_interrupted", "The worker that was carrying out this review was stopped.")
        raise
    except Exception as exc:  # noqa: BLE001 - never leave a review stuck in "running"
        logger.exception("review %s crashed", review_id)
        values = _error("internal_error", f"Unexpected error during the review: {type(exc).__name__}: {redact_text(str(exc))}")
    finally:
        values |= {"finished_at": utcnow(), "heartbeat_at": utcnow(), "duration_ms": round((time.perf_counter() - started) * 1000, 1), "control": "none"}
        await asyncio.shield(_store(platform, review_id, **values))
    logger.info("review finished", extra={"review": review_id, "status": values["status"], "verdict": values.get("verdict")})
    return str(values["status"])


def _error(kind: str, message: str) -> dict[str, Any]:
    return {"status": "error", "error": {"kind": kind, "message": message}}


async def _store(platform: PlatformContext, review_id: str, **values: Any) -> None:
    async with platform.session() as session:
        await session.execute(update(TaskReview).where(TaskReview.id == review_id).values(**values))


@asynccontextmanager
async def _heartbeat(platform: PlatformContext, review_id: str) -> AsyncIterator[None]:
    async def beat() -> None:
        while True:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            try:
                await _store(platform, review_id, heartbeat_at=utcnow())
            except Exception:  # noqa: BLE001 - the next one may work
                logger.warning("heartbeat of review %s failed", review_id, exc_info=True)

    task = asyncio.create_task(beat())
    try:
        yield
    finally:
        task.cancel()


async def _review(platform: PlatformContext, review_id: str) -> dict[str, Any]:
    control = DbRunControl(platform, review_id, table=TaskReview)
    # ---- 1. the checks
    async with platform.session() as session:
        row = await session.get(TaskReview, review_id)
        if row is None:
            raise _Cancelled()
        definition = TaskDefinition.model_validate(row.config["definition"])
        task = await session.get(Task, row.task_id)
        config: dict[str, Any] = dict(row.config)
        # The stored validation counts only if the task is still what is being reviewed.
        same = task is not None and await present_version(platform, session, task) == (row.definition_hash, row.package_hash)
        checks, facts, evidence = await examine(platform, session, definition, task_id=row.task_id, row=task if same else None)
        run = await session.get(Run, row.run_id) if row.run_id else None
        model_id, run_id = row.model_id, row.run_id
    if run_id and run is None:
        raise _Failed("setup_error", "The run no longer exists.")
    report: dict[str, Any] = {"stage": "model" if model_id else None, "checks": [check.model_dump(mode="json") for check in checks], "facts": facts}
    if not model_id:
        verdict, reasons = conclude(checks, None)
        return {"status": "completed", "verdict": verdict, "report": {**report, "reasons": reasons}}
    await _store(platform, review_id, report=report)
    if await control.poll() == ControlSignal.cancel:
        raise _Cancelled()

    # ---- 2. the model
    async with platform.session() as session:
        entry = await usable_model(session, model_id)
        model = to_model_config(platform, entry)
        model.context_window = default_context_window(entry)
    if model.api_key is None and model.provider not in KEYLESS_PROVIDERS:
        raise _Failed("setup_error", f"No API key is stored for model {model.display_name!r}. Add one on the Models page.")
    events, changes = await _run_material(platform, run) if run is not None else ([], None)
    room, output = budget(model.context_window, model.max_output_tokens)
    system = instructions(run is not None)
    shown = material(definition, evidence, checks, run=run, events=events, run_changes=changes, focus=config.get("focus") or "", most=room)
    await _store(platform, review_id, config={**config, "shown": {"system": system, "material": shown}})

    try:
        adapter = await resolve_adapter(model)
    except ModelError as exc:
        raise _Failed("model_error", f"The model cannot be used: {redact_text(str(exc), (model.api_key or '',))}") from exc
    try:
        answer = await _ask(platform, review_id, adapter, model, [Message(role="system", content=system), Message(role="user", content=shown)], control, with_run=run is not None, output=output)
    finally:
        try:
            await adapter.aclose()
        except Exception:  # noqa: BLE001
            logger.warning("closing the model adapter failed", exc_info=True)

    # ---- 3. the verdict
    verdict, reasons = conclude(checks, answer)
    score = round(sum(item.score for item in answer.scores) / len(answer.scores), 2)
    return {"status": "completed", "verdict": verdict, "score": score, "report": {**report, "stage": None, "answer": answer.model_dump(mode="json"), "reasons": reasons}}


async def _run_material(platform: PlatformContext, run: Run) -> tuple[list[dict[str, Any]], StateDiff | None]:
    async with platform.session() as session:
        events = (await session.scalars(select(RunEvent.payload).where(RunEvent.run_id == run.id).order_by(RunEvent.seq).limit(2000))).all()
        try:
            changes = StateDiff.model_validate({key: value for key, value in (await run_diff(platform, session, run.id, max_rows=60)).items() if key in StateDiff.model_fields})
        except (DomainError, OSError):  # removed by the retention clean-up
            changes = None
    return list(events), changes


async def _ask(
    platform: PlatformContext, review_id: str, adapter: ModelAdapter, model: ModelConfig, messages: list[Message], control: DbRunControl, *, with_run: bool, output: int
) -> Answer:
    """Ask until the answer is usable: a model that forgets a part is told which one."""
    deadline = time.monotonic() + MAX_MODEL_SECONDS
    params = SamplingParams(
        temperature=model.temperature,
        max_output_tokens=output,
        timeout_seconds=max(model.timeout_seconds, MIN_CALL_TIMEOUT),
        extra=dict(model.extra_params),
    )
    tools = [tool_spec(with_run)]
    secrets = (model.api_key,) if model.api_key else ()
    problem = ""
    for attempt in range(1, MAX_ANSWERS + 1):
        retries = 0
        while True:
            try:
                response = await _watched(adapter.generate(messages, tools, params), control, deadline)
                break
            except TransientModelError as exc:
                retries += 1
                if retries > MAX_CALL_RETRIES:
                    raise _Failed("model_error", f"The model could not be reached after {retries} attempts: {redact_text(str(exc), secrets)}") from exc
                await _watched(asyncio.sleep(min(2.0 * 2 ** (retries - 1), 10.0)), control, deadline)
            except ModelError as exc:
                raise _Failed("model_error", f"The model refused the review: {redact_text(str(exc), secrets)}") from exc
        used, written = response.usage.tokens_in, response.usage.tokens_out
        await _store(
            platform,
            review_id,
            tokens_in=TaskReview.tokens_in + used,
            tokens_out=TaskReview.tokens_out + written,
            estimated_cost=TaskReview.estimated_cost + model.pricing.cost(used, written),
        )
        try:
            return read_answer(response, with_run=with_run, last_chance=attempt == MAX_ANSWERS)
        except AnswerProblem as exc:
            problem = str(exc)
            messages = [*messages, *send_back(response, problem)]
    raise _Failed("unusable_answer", f"The model did not hand in a usable review in {MAX_ANSWERS} attempts. Last problem: {problem}")


async def _watched(awaitable: Awaitable[Any], control: DbRunControl, deadline: float) -> Any:
    """Wait for something slow, but stop when the review is cancelled or takes too long."""
    task = asyncio.ensure_future(awaitable)
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=0.5)
            if done:
                return task.result()
            if await control.poll() == ControlSignal.cancel:
                raise _Cancelled()
            if time.monotonic() >= deadline:
                raise _Failed("timeout", f"The model did not finish the review within {MAX_MODEL_SECONDS / 60:.0f} minutes.")
    finally:
        if not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass


async def reap_stale_reviews(platform: PlatformContext, *, now: datetime | None = None, stale_seconds: float = STALE_SECONDS) -> list[str]:
    """Close reviews whose worker died."""
    now = now or utcnow()
    reaped = []
    async with platform.session() as session:
        for row in (await session.scalars(select(TaskReview).where(TaskReview.status == "running"))).all():
            if row.heartbeat_at is not None and row.heartbeat_at > now - timedelta(seconds=stale_seconds):
                continue
            row.status, row.control, row.finished_at = "error", "none", now
            row.error = {"kind": "worker_lost", "message": "The worker that was carrying out this review stopped responding."}
            reaped.append(row.id)
    return reaped
