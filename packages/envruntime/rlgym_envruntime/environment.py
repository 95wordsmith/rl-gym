"""The uniform episode interface: ``reset / step / state_snapshot / close`` (spec §3).

One ``Environment`` object drives exactly one isolated database. All episode bookkeeping is persisted
in that database (D-06), so a second process can ``attach`` to the same instance later.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rlgym_core import (
    SUBMIT_FINAL_ANSWER_TOOL,
    ActingPrincipal,
    Action,
    EpisodeConfig,
    EpisodeStatus,
    EvaluationReport,
    FinalAnswerAction,
    GymManifest,
    InitialStateRef,
    Observation,
    SnapshotRef,
    StateDiff,
    StateDiffSummary,
    StepInfo,
    StepResult,
    ToolCallAction,
    ToolDefinition,
    ToolSpec,
    parse_action,
    summarize_changes,
    to_iso,
)
from rlgym_sdk import (
    META_TABLE,
    STEPS_TABLE,
    FrozenClock,
    GymDatabase,
    Principal,
    ToolContext,
    ensure_internal_tables,
)
from rlgym_toolexec import ExecutionOutcome, ToolExecutor
from sqlalchemy import inspect

from .diff import TableDump, diff_dumps, dump_database
from .package import GymPackage
from .snapshots import SnapshotStore
from .sqlite_backend import DbHandle, copy_database, open_sqlite

logger = logging.getLogger("rlgym.envruntime")

STATUS_KEY = "episode_status"

SUBMIT_TOOL_SPEC = ToolSpec(
    name=SUBMIT_FINAL_ANSWER_TOOL,
    description="Submit your final answer and end the task. Call this exactly once, when all work is complete.",
    input_schema={
        "type": "object",
        "properties": {"answer": {"type": "string", "description": "Final answer / summary for the user."}},
        "required": ["answer"],
        "additionalProperties": False,
    },
)


class EpisodeStateError(RuntimeError):
    """The requested operation is not valid in the episode's current state."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


class EpisodeConfigError(ValueError):
    """The episode could not be initialised (bad principal, unknown initial state, …)."""


@dataclass
class EpisodeView:
    """Everything an evaluator needs at episode end."""

    package: GymPackage
    status: EpisodeStatus
    store: SnapshotStore
    initial_hash: str
    final_hash: str
    trajectory: list[dict[str, Any]]
    principal: Principal


EpisodeEvaluator = Callable[[EpisodeView], EvaluationReport | None]
SourceResolver = Callable[[GymPackage, InitialStateRef], Path]


def resolve_principal(db: GymDatabase, manifest: GymManifest, override: ActingPrincipal | None = None) -> Principal:
    default = manifest.environment.acting_principal
    spec = override or default
    if not db.has_table(spec.table):
        raise EpisodeConfigError(f"acting principal table {spec.table!r} does not exist")
    pk = inspect(db.connection).get_pk_constraint(spec.table).get("constrained_columns") or ["id"]
    row = db.get(spec.table, spec.user_id, column=pk[0])
    if row is None:
        raise EpisodeConfigError(f"acting principal {spec.user_ref!r} was not found in the initial state")
    role = spec.role or row.get("role") or (default.role if spec.user_ref == default.user_ref else None)
    roles = manifest.environment.roles
    if not roles:
        permissions: frozenset[str] = frozenset({"*"})
    elif role in roles:
        permissions = frozenset(roles[role])
    else:
        raise EpisodeConfigError(f"role {role!r} of principal {spec.user_ref!r} is not defined in environment.roles")
    record = {key: value for key, value in row.items() if isinstance(value, (str, int, float, bool)) or value is None}
    return Principal(
        user_ref=spec.user_ref, table=spec.table, user_id=spec.user_id, role=role, permissions=permissions, record=record
    )


class Environment:
    """In-process environment for one gym instance backed by a SQLite file."""

    def __init__(
        self,
        *,
        package: GymPackage,
        db_path: Path,
        store: SnapshotStore,
        resolve_source: SourceResolver,
        evaluator: EpisodeEvaluator | None = None,
        instance_id: str | None = None,
    ) -> None:
        self.package = package
        self.db_path = Path(db_path)
        self.store = store
        self.instance_id = instance_id
        self._resolve_source = resolve_source
        self._evaluator = evaluator
        self._handle: DbHandle | None = None
        self._status: EpisodeStatus | None = None
        self._principal: Principal | None = None
        self._executor: ToolExecutor | None = None
        self._initial_dump: dict[str, TableDump] | None = None
        self._last_summary: StateDiffSummary | None = None

    # ------------------------------------------------------------------ plumbing
    @property
    def db(self) -> GymDatabase:
        if self._handle is None:
            if not self.db_path.is_file():
                raise EpisodeStateError("NOT_RESET", "environment has no state yet; call reset() first")
            self._handle = open_sqlite(self.db_path)
        return self._handle.db

    def release(self) -> None:
        """Close the database connection (the instance stays on disk)."""
        if self._handle is not None:
            self._handle.close()
            self._handle = None

    def set_evaluator(self, evaluator: EpisodeEvaluator | None) -> None:
        self._evaluator = evaluator

    def _load_status(self) -> EpisodeStatus | None:
        if not self.db.has_table(META_TABLE):
            return None
        raw = self.db.scalar(f"SELECT value FROM {META_TABLE} WHERE key = :k", k=STATUS_KEY)
        return EpisodeStatus.model_validate_json(raw) if raw else None

    def _save_status(self) -> None:
        assert self._status is not None
        payload = self._status.model_dump_json()
        db = self.db
        with db.transaction():
            if db.execute(f"UPDATE {META_TABLE} SET value = :v WHERE key = :k", v=payload, k=STATUS_KEY) == 0:
                db.insert(META_TABLE, {"key": STATUS_KEY, "value": payload})

    def attach(self) -> Environment:
        """Load the persisted episode state of an existing instance."""
        self._status = self._load_status()
        if self._status is not None:
            self._principal = Principal.from_dict(self._status.principal)
            self._build_executor()
        return self

    @property
    def status(self) -> EpisodeStatus:
        if self._status is None:
            self.attach()
        if self._status is None:
            raise EpisodeStateError("NOT_RESET", "environment has not been reset")
        return self._status

    @property
    def principal(self) -> Principal:
        _ = self.status
        assert self._principal is not None
        return self._principal

    @property
    def is_active(self) -> bool:
        return self._status is not None and self._status.status == "active"

    def _build_executor(self) -> None:
        assert self._status is not None
        config = self._status.config
        self._executor = ToolExecutor(
            self.package.registry,
            self.package.load_implementations(),
            limits=self.package.manifest.limits,
            policy=config.tool_policy,
            validate_outputs=config.validate_outputs,
        )

    @property
    def executor(self) -> ToolExecutor:
        _ = self.status
        assert self._executor is not None
        return self._executor

    def clock(self) -> FrozenClock:
        status = self.status
        return FrozenClock(status.initial_time, status.time_advance_per_step_seconds, status.step_index)

    # ------------------------------------------------------------------ tools exposed to the agent
    def exposed_tools(self) -> list[ToolDefinition]:
        return self.executor.exposed_tools()

    def tool_specs(self) -> list[ToolSpec]:
        specs = self.executor.tool_specs()
        if self.status.config.enable_submit_tool:
            specs.append(SUBMIT_TOOL_SPEC)
        return specs

    # ------------------------------------------------------------------ reset
    def reset(self, *, seed: int = 0, initial_state: InitialStateRef | None = None, episode_config: EpisodeConfig | None = None) -> Observation:
        initial_state = initial_state or InitialStateRef()
        config = episode_config or EpisodeConfig()
        manifest = self.package.manifest

        self.release()
        source = self._resolve_source(self.package, initial_state)
        copy_database(source, self.db_path)
        self._initial_dump = None
        self._last_summary = None
        # The previous episode is gone with its database: if anything below fails there is no episode.
        self._status = self._principal = self._executor = None

        db = self.db
        with db.transaction():
            ensure_internal_tables(db)
            db.execute(f"DELETE FROM {META_TABLE}")
            db.execute(f"DELETE FROM {STEPS_TABLE}")

        missing = [t for t in manifest.database.required_tables if not db.has_table(t)]
        if missing:
            raise EpisodeConfigError(f"initial state is missing required tables: {', '.join(missing)}")

        self._principal = resolve_principal(db, manifest, config.acting_principal_override)
        self._status = EpisodeStatus(
            seed=seed,
            initial_time=config.initial_time or manifest.environment.initial_time,
            time_advance_per_step_seconds=manifest.environment.time_advance_per_step_seconds,
            principal=self._principal.to_dict(),
            config=config,
            gym_id=self.package.id,
            gym_version=self.package.version,
        )
        changes_before = self._row_changes()
        extra_info = self._run_init_hook()
        pristine = changes_before is not None and self._row_changes() == changes_before
        self._save_status()
        # A copy the init hook did not touch has the same logical state as every other fresh copy of
        # the same source, so its content-addressed snapshot is already known.
        snapshot_hash = self.store.known_initial(source) if pristine else None
        if snapshot_hash is None:
            snapshot_hash = self.store.put_sqlite(self.db_path, gym_id=self.package.id, gym_version=self.package.version).snapshot_hash
            if pristine:
                self.store.remember_initial(source, snapshot_hash)
        self._status.initial_snapshot_hash = snapshot_hash
        self._save_status()
        self._build_executor()
        return self.initial_observation(extra_info)

    def _row_changes(self) -> int | None:
        """Rows modified on this connection so far (``None`` when the driver cannot tell)."""
        if self._handle is None:
            return None
        raw = getattr(self._handle.connection.connection, "driver_connection", None)
        return getattr(raw, "total_changes", None)

    def _run_init_hook(self) -> dict[str, Any]:
        module = self.package.load_init_module()
        hook = getattr(module, "on_reset", None) if module is not None else None
        if not callable(hook):
            return {}
        assert self._principal is not None and self._status is not None
        ctx = ToolContext(
            db=self.db, clock=self.clock(), principal=self._principal, seed=self._status.seed, limits=self.package.manifest.limits
        )
        try:
            with self.db.transaction():
                result = hook(ctx)
        except Exception as exc:
            self._status = self._principal = None  # the episode never started
            raise EpisodeConfigError(f"environment init script failed: {type(exc).__name__}: {exc}") from exc
        return result if isinstance(result, dict) else {}

    def describe(self) -> dict[str, Any]:
        """Environment info for the initial observation and the agent's instructions."""
        status = self.status
        principal = self.principal
        manifest = self.package.manifest
        return {
            "gym": {"id": manifest.id, "name": manifest.name, "version": manifest.version, "domain": manifest.domain},
            "current_time": to_iso(self.clock().now()),
            "time_advance_per_step_seconds": status.time_advance_per_step_seconds,
            "principal": principal_summary(principal),
            "instructions": self.package.instructions,
            "tools": [spec.name for spec in self.tool_specs()],
            "limits": status.config.limits.model_dump(),
            "writes_allowed": status.config.tool_policy.allow_writes,
        }

    def initial_observation(self, extra: dict[str, Any] | None = None) -> Observation:
        info = self.describe()
        if extra:
            info["extra"] = extra
        prompt = self.status.config.user_prompt
        who = info["principal"]
        lines = []
        if prompt:
            lines += [f"Task: {prompt}", ""]
        lines += [
            f"Environment: {info['gym']['name']} ({info['gym']['id']}@{info['gym']['version']})",
            f"Current time: {info['current_time']}",
            f"You are acting as {who.get('name') or who['user_id']} ({who['user_id']}), role: {who.get('role') or 'n/a'}.",
        ]
        if info["instructions"]:
            lines += ["", info["instructions"]]
        return Observation(kind="initial", text="\n".join(lines), data={"task_prompt": prompt, "environment": info})

    # ------------------------------------------------------------------ step
    def _require_active(self) -> EpisodeStatus:
        status = self.status
        if status.status != "active":
            raise EpisodeStateError(
                "EPISODE_OVER", f"episode is {status.status} ({status.termination_reason}); call reset() to start a new one"
            )
        return status

    def step(self, action: Action | dict[str, Any]) -> StepResult:
        action = parse_action(action)
        status = self._require_active()
        config = status.config

        if (
            isinstance(action, ToolCallAction)
            and config.enable_submit_tool
            and action.tool_name == SUBMIT_FINAL_ANSWER_TOOL
        ):
            action = FinalAnswerAction(type="final_answer", content=str(action.arguments.get("answer", "")))
        if isinstance(action, FinalAnswerAction):
            return self._finish("terminated", "final_answer", final_answer=action.content)

        if status.tool_calls >= config.limits.max_tool_calls:
            return self._finish("truncated", "max_tool_calls")
        if config.enforce_step_limit and status.step_index >= config.limits.max_steps:
            return self._finish("truncated", "max_steps")

        clock = self.clock()
        ctx = ToolContext(
            db=self.db, clock=clock, principal=self.principal, seed=status.seed, limits=self.package.manifest.limits
        )
        if action.argument_error:
            outcome = self.executor.reject_unparsable(action.tool_name, action.argument_error)
        else:
            outcome = self.executor.execute(action.tool_name, action.arguments, ctx)
        delta = self._shaping_delta(outcome)

        step_index = status.step_index
        status.step_index += 1
        status.tool_calls += 1
        status.per_step_shaping.append(delta)
        status.shaping_total = round(status.shaping_total + delta, 10)
        self._record_step(step_index, action, outcome, clock, delta)

        summary = None
        if config.step_diff:
            if outcome.wrote or self._last_summary is None:
                self._last_summary = self.diff_summary()
            summary = self._last_summary
        if outcome.gym_bugs:
            logger.warning("gym bug(s) in %s: %s", self.package.ref, "; ".join(outcome.gym_bugs))

        info = StepInfo(
            step_index=step_index,
            env_time=clock.now(),
            duration_ms=outcome.duration_ms,
            tool_name=action.tool_name,
            tool_status=outcome.status,
            error_code=outcome.error_code,
            shaping_delta=delta,
            shaping_reason=outcome.shaping_kind if delta else None,
            state_diff=summary,
            events=outcome.events,
            gym_bugs=outcome.gym_bugs,
            steps_used=status.step_index,
            tool_calls_used=status.tool_calls,
        )
        observation = Observation(
            kind="tool_result", text=outcome.text, data=outcome.wire, tool_name=action.tool_name, call_id=action.call_id
        )
        return StepResult(observation=observation, reward=delta, terminated=False, truncated=False, info=info)

    def _shaping_delta(self, outcome: ExecutionOutcome) -> float:
        shaping = self.status.config.shaping
        if not shaping.enabled or outcome.shaping_kind is None:
            return 0.0
        return float(getattr(shaping, outcome.shaping_kind))

    def _record_step(self, step_index: int, action: ToolCallAction, outcome: ExecutionOutcome, clock: FrozenClock, delta: float) -> None:
        payload = self.status.model_dump_json()
        db = self.db
        with db.transaction():
            db.insert(
                STEPS_TABLE,
                {
                    "step_index": step_index,
                    "tool_name": action.tool_name,
                    "call_id": action.call_id,
                    "arguments": json.dumps(action.arguments, default=str),
                    "result": json.dumps(outcome.wire, default=str),
                    "status": outcome.status,
                    "error_code": outcome.error_code,
                    "env_time": to_iso(clock.now()),
                    "duration_ms": outcome.duration_ms,
                    "shaping_delta": delta,
                    "events": json.dumps(outcome.events, default=str),
                },
            )
            db.execute(f"UPDATE {META_TABLE} SET value = :v WHERE key = :k", v=payload, k=STATUS_KEY)

    def trajectory(self) -> list[dict[str, Any]]:
        """The observable tool-call log of this episode (env-level; independent of any agent)."""
        rows = self.db.query(f"SELECT * FROM {STEPS_TABLE} ORDER BY step_index")
        return [
            {
                "step": row["step_index"],
                "type": "tool_call",
                "tool_name": row["tool_name"],
                "tool_call_id": row["call_id"],
                "arguments": json.loads(row["arguments"]),
                "result": json.loads(row["result"]),
                "status": row["status"],
                "error_code": row["error_code"],
                "env_time": row["env_time"],
                "duration_ms": row["duration_ms"],
                "reward_shaping_delta": row["shaping_delta"],
                "events": json.loads(row["events"] or "[]"),
            }
            for row in rows
        ]

    # ------------------------------------------------------------------ episode end
    def truncate(self, reason: str) -> StepResult:
        """End the episode because a limit was hit (the episode is still evaluated)."""
        self._require_active()
        return self._finish("truncated", reason)

    def abort(self, reason: str) -> StepResult:
        """End the episode without evaluation (cancellation, fatal error)."""
        self._require_active()
        return self._finish("closed", reason, evaluate=False)

    def _finish(
        self, kind: str, reason: str, *, final_answer: str | None = None, evaluate: bool = True, snapshot: bool = True
    ) -> StepResult:
        started = time.perf_counter()
        status = self.status
        clock = self.clock()
        status.status = kind  # type: ignore[assignment]
        status.termination_reason = reason
        status.final_answer = final_answer
        self._save_status()
        summary = None
        if snapshot:
            final_ref = self.store.put_sqlite(self.db_path, gym_id=self.package.id, gym_version=self.package.version)
            status.final_snapshot_hash = final_ref.snapshot_hash
            self._save_status()
            summary = self.diff_summary()

        report: EvaluationReport | None = None
        if evaluate and snapshot and self._evaluator is not None:
            report = self._evaluator(self.episode_view())
        reward = 0.0
        if report is not None:
            # Sum of all step rewards over the episode == shaped reward.
            reward = round(report.shaped_reward - status.shaping_total, 10)

        data: dict[str, Any] = {"termination_reason": reason, "final_answer": final_answer}
        text = f"Episode ended: {reason}."
        info = StepInfo(
            step_index=status.step_index,
            env_time=clock.now(),
            duration_ms=round((time.perf_counter() - started) * 1000, 3),
            termination_reason=reason,
            state_diff=summary,
            steps_used=status.step_index,
            tool_calls_used=status.tool_calls,
            evaluation=report.model_dump(mode="json") if report is not None else None,
        )
        return StepResult(
            observation=Observation(kind="final", text=text, data=data),
            reward=reward,
            terminated=kind == "terminated",
            truncated=kind == "truncated",
            info=info,
        )

    def episode_view(self) -> EpisodeView:
        status = self.status
        if not status.initial_snapshot_hash or not status.final_snapshot_hash:
            raise EpisodeStateError("NOT_FINISHED", "episode has no final snapshot yet")
        return EpisodeView(
            package=self.package,
            status=status,
            store=self.store,
            initial_hash=status.initial_snapshot_hash,
            final_hash=status.final_snapshot_hash,
            trajectory=self.trajectory(),
            principal=self.principal,
        )

    # ------------------------------------------------------------------ state
    def state_snapshot(self) -> SnapshotRef:
        """Content-addressed snapshot of the current state."""
        _ = self.db
        return self.store.put_sqlite(self.db_path, gym_id=self.package.id, gym_version=self.package.version)

    def _initial(self) -> dict[str, TableDump]:
        if self._initial_dump is None:
            initial_hash = self.status.initial_snapshot_hash
            if not initial_hash:
                raise EpisodeStateError("NOT_RESET", "environment has no initial snapshot")
            handle = self.store.open(initial_hash)
            try:
                self._initial_dump = dump_database(handle.db, for_hash=True)
            finally:
                handle.close()
        return self._initial_dump

    def diff(self, *, max_rows: int | None = None) -> StateDiff:
        """Row-level diff of the current state against the episode's initial snapshot."""
        changes = diff_dumps(self._initial(), dump_database(self.db, for_hash=True))
        diff = StateDiff.from_changes(changes, initial_hash=self.status.initial_snapshot_hash)
        if max_rows is not None and len(diff.changes) > max_rows:
            diff.changes = diff.changes[:max_rows]
            diff.truncated = True
        return diff

    def diff_summary(self) -> StateDiffSummary:
        return summarize_changes(diff_dumps(self._initial(), dump_database(self.db, for_hash=True)))

    def close(self) -> None:
        """End the episode if it is still running (no evaluation, no final snapshot) and release the database."""
        try:
            if self.db_path.is_file() and self._load_status() is not None and self.status.status == "active":
                self._finish("closed", "closed", evaluate=False, snapshot=False)
        finally:
            self.release()


def principal_summary(principal: Principal) -> dict[str, Any]:
    record = principal.record
    summary: dict[str, Any] = {"user_id": principal.user_id, "user_ref": principal.user_ref, "role": principal.role}
    for key in ("name", "full_name", "display_name", "email", "title", "team", "department"):
        if record.get(key) not in (None, ""):
            summary[key] = record[key]
    if "name" not in summary:
        for key in ("full_name", "display_name"):
            if key in summary:
                summary["name"] = summary[key]
                break
    return summary
