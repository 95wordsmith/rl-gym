"""Worker-side plumbing between the agent engine and the platform database."""

from __future__ import annotations

import time
from typing import Any

from rlgym_agent import ControlSignal
from rlgym_core import StepType, TrajectoryStep
from sqlalchemy import select, update

from ..context import PlatformContext
from ..db import utcnow
from ..events import run_channel
from ..models import Run, RunEvent
from ..security import scrub_secrets


class DbEventSink:
    """Persists every trajectory event, keeps the run's live counters current, then wakes listeners (D-10)."""

    def __init__(self, platform: PlatformContext, run_id: str, *, secrets: tuple[str, ...] = ()) -> None:
        self.platform = platform
        self.run_id = run_id
        self.secrets = secrets
        self.seq = 0
        self.tool_calls = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.cost = 0.0

    async def emit(self, step: TrajectoryStep) -> TrajectoryStep:
        self.seq += 1
        step.seq = self.seq
        payload = scrub_secrets(step.model_dump(mode="json"), self.secrets)
        values: dict[str, object] = {"last_seq": self.seq, "heartbeat_at": utcnow()}
        data = step.data or {}
        if step.type == StepType.agent_message:
            self.tokens_in += step.tokens_in or 0
            self.tokens_out += step.tokens_out or 0
            self.cost += float(data.get("estimated_cost") or 0.0)
            values.update(steps=step.step, tokens_in=self.tokens_in, tokens_out=self.tokens_out, estimated_cost=round(self.cost, 8))
        elif step.type == StepType.tool_result:
            self.tool_calls = int(data.get("tool_calls_used") or self.tool_calls + 1)
            values["tool_calls"] = self.tool_calls
        elif step.type == StepType.system_event and step.status == "paused":
            values["status"] = "paused"
        elif step.type == StepType.system_event and step.status == "resumed":
            values["status"] = "running"
        async with self.platform.session() as session:
            session.add(
                RunEvent(
                    run_id=self.run_id,
                    seq=self.seq,
                    step=step.step,
                    type=step.type.value,
                    tool_name=step.tool_name,
                    status=step.status,
                    timestamp=step.timestamp,
                    duration_ms=step.duration_ms,
                    payload=payload,
                )
            )
            await session.execute(update(Run).where(Run.id == self.run_id).values(**values))
        await self.platform.bus.publish(run_channel(self.run_id), {"seq": self.seq})
        return step


class DbRunControl:
    """Reads the control flag of a run (or of another record with the same columns) and keeps its heartbeat fresh."""

    def __init__(
        self, platform: PlatformContext, record_id: str, *, table: Any = Run, cache_seconds: float = 0.25, heartbeat_seconds: float = 15.0
    ) -> None:
        self.platform = platform
        self.record_id = record_id
        self.table = table
        self._cache_seconds = cache_seconds
        self._heartbeat_seconds = heartbeat_seconds
        self._checked = 0.0
        self._beat = time.monotonic()
        self._signal = ControlSignal.none

    async def poll(self) -> ControlSignal:
        now = time.monotonic()
        if now - self._checked < self._cache_seconds:
            return self._signal
        self._checked = now
        async with self.platform.sessions() as session:
            control = await session.scalar(select(self.table.control).where(self.table.id == self.record_id))
            if now - self._beat >= self._heartbeat_seconds:
                self._beat = now
                await session.execute(update(self.table).where(self.table.id == self.record_id).values(heartbeat_at=utcnow()))
                await session.commit()
        try:
            self._signal = ControlSignal(control or "none")
        except ValueError:
            self._signal = ControlSignal.none
        return self._signal
