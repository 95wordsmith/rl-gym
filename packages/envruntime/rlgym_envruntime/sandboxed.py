"""Environments for untrusted (uploaded) gyms: their code executes only inside the sandbox (spec §21).

Division of labour (D-08):

* **Inside a container** — everything that executes package code: building the template (schema, seed
  SQL and seed scripts), the reset hook, every tool implementation and every Python verifier.
* **In the platform process** — everything that decides and records: tool policy, permissions, argument
  and output schema validation, limits, the step log, snapshots, diffs and all non-Python verifiers.
  These only ever look at *data* (the SQLite file and JSON) coming back from the container.

Containers have no network and no mounts, so the gym package and the database travel over the JSON-RPC
channel: one request in, one response out, one short-lived container per operation.
"""

from __future__ import annotations

import base64
import logging
import sqlite3
import uuid
from collections.abc import Iterable
from functools import cached_property
from pathlib import Path
from typing import Any, Protocol

from rlgym_core import ToolDefinition
from rlgym_sdk import META_TABLE, STEPS_TABLE, ToolContext, ToolError, ensure_internal_tables
from rlgym_toolexec import ToolExecutor

from .environment import Environment
from .package import GymPackage, GymPackageError
from .sqlite_backend import _replace, integrity_problems, sqlite_session

logger = logging.getLogger("rlgym.envruntime.sandbox")

SQLITE_MAGIC = b"SQLite format 3\x00"
#: Upper bound for a database coming back from a container.
MAX_DATABASE_BYTES = 512 * 1024 * 1024
DEFAULT_TOOL_TIMEOUT = 30.0
DEFAULT_BUILD_TIMEOUT = 180.0
DEFAULT_VALIDATE_TIMEOUT = 900.0


class SandboxError(RuntimeError):
    """The sandbox itself failed (unavailable, timed out, crashed, malformed response)."""

    def __init__(self, kind: str, message: str) -> None:
        self.kind = kind
        self.message = message
        super().__init__(f"{kind}: {message}")


class SandboxTransport(Protocol):
    """Sends one JSON-RPC request to a fresh sandbox container and returns its response."""

    def call(self, request: dict[str, Any], *, timeout: float) -> dict[str, Any]: ...


def encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def decode(text: Any) -> bytes:
    if not isinstance(text, str):
        raise SandboxError("bad_response", "the sandbox returned no binary payload where one was expected")
    try:
        return base64.b64decode(text, validate=True)
    except ValueError as exc:
        raise SandboxError("bad_response", "the sandbox returned a malformed binary payload") from exc


def check_database_bytes(data: bytes) -> None:
    if len(data) > MAX_DATABASE_BYTES:
        raise SandboxError("bad_response", f"the database returned by the sandbox is too large ({len(data)} bytes)")
    if not data.startswith(SQLITE_MAGIC):
        raise SandboxError("bad_response", "the sandbox did not return a SQLite database")


class SandboxGym:
    """The sandbox operations of one gym package."""

    def __init__(self, transport: SandboxTransport, package: GymPackage, *, tool_timeout: float | None = None) -> None:
        self.transport = transport
        self.package = package
        self.tool_timeout = tool_timeout or float(getattr(package.manifest.limits, "tool_timeout_seconds", 0) or DEFAULT_TOOL_TIMEOUT)

    @cached_property
    def _package_zip(self) -> str:
        return encode(self.package.to_zip_bytes())

    def _call(self, op: str, payload: dict[str, Any], timeout: float) -> dict[str, Any]:
        response = self.transport.call({"op": op, "package": self._package_zip, "timeout_seconds": timeout, **payload}, timeout=timeout)
        if not isinstance(response, dict):
            raise SandboxError("bad_response", "the sandbox returned a malformed response")
        if not response.get("ok"):
            error = response.get("error") or {}
            raise SandboxError(str(error.get("kind") or "sandbox_error"), str(error.get("message") or "the sandbox reported a failure")[:2000])
        return response

    def discover(self) -> dict[str, Any]:
        """Which tools have an implementation (``implemented`` / ``missing`` / ``import_error``)."""
        return self._call("discover", {}, DEFAULT_BUILD_TIMEOUT)

    def build_template(self) -> bytes:
        """Schema + migrations + seed, executed in the container. Returns the template database."""
        response = self._call("build_template", {}, DEFAULT_BUILD_TIMEOUT)
        if response.get("problems"):
            raise GymPackageError([str(problem) for problem in response["problems"]])
        data = decode(response.get("db"))
        check_database_bytes(data)
        return data

    def init_hook(self, database: bytes, context: dict[str, Any]) -> tuple[bytes | None, dict[str, Any]]:
        response = self._call("init_hook", {"db": encode(database), "context": context}, self.tool_timeout)
        if response.get("failure"):
            raise SandboxHookError(str(response["failure"]))
        new_database = decode(response["db"]) if response.get("db") else None
        if new_database is not None:
            check_database_bytes(new_database)
        info = response.get("info")
        return new_database, info if isinstance(info, dict) else {}

    def call_tool(self, database: bytes, tool_name: str, arguments: dict[str, Any], context: dict[str, Any], *, read_only: bool) -> dict[str, Any]:
        return self._call(
            "call_tool",
            {"db": encode(database), "tool": tool_name, "arguments": arguments, "context": context, "read_only": read_only},
            self.tool_timeout,
        )

    def validate(self, *, strict: bool = False, timeout: float = DEFAULT_VALIDATE_TIMEOUT, template: bytes | None = None) -> dict[str, Any]:
        """Run the full gym validation inside one container. Returns ``{"report": …, "template": bytes | None}``.

        ``template`` replaces the package's own schema + seed with an existing database (a database the
        user associated with the gym during registration).
        """
        payload: dict[str, Any] = {"strict": strict}
        if template is not None:
            payload["template"] = encode(template)
        response = self._call("validate_gym", payload, timeout)
        template = None
        if response.get("template"):
            template = decode(response["template"])
            check_database_bytes(template)
        return {"report": response.get("report") or {}, "template": template}


class SandboxHookError(RuntimeError):
    """The gym's reset hook failed inside the sandbox."""


class SandboxToolCrash(RuntimeError):
    """A tool implementation raised an unexpected exception inside the sandbox."""


class SandboxPythonRunner:
    """Runs Python verifiers in the sandbox (``rlgym_evaluation.PythonVerifierRunner``)."""

    def __init__(self, transport: SandboxTransport) -> None:
        self.transport = transport

    def run_verifier(
        self,
        *,
        code: str,
        entrypoint: str,
        initial_db_path: str,
        final_db_path: str,
        trajectory: list[dict[str, Any]],
        task: dict[str, Any],
        timeout_seconds: float,
    ) -> dict[str, Any]:
        request = {
            "op": "run_verifier",
            "code": code,
            "entrypoint": entrypoint,
            "initial_db": encode(Path(initial_db_path).read_bytes()),
            "final_db": encode(Path(final_db_path).read_bytes()),
            "trajectory": trajectory,
            "task": task,
            "timeout_seconds": timeout_seconds,
        }
        response = self.transport.call(request, timeout=timeout_seconds)
        if not isinstance(response, dict):
            raise SandboxError("bad_response", "the sandbox returned a malformed response")
        if not response.get("ok"):
            error = response.get("error") or {}
            kind = str(error.get("kind") or "sandbox_error")
            message = str(error.get("message") or "the verifier could not be run")[:2000]
            if kind == "timeout":
                raise TimeoutError(f"the verifier exceeded its time limit of {timeout_seconds:g} s")
            raise SandboxError(kind, message)
        if response.get("failure"):
            # The verifier's own code raised: a verifier error, not a failed check.
            raise RuntimeError(str(response["failure"])[:2000])
        result = response.get("result")
        if not isinstance(result, dict) or "passed" not in result:
            raise SandboxError("bad_response", "the verifier returned no result")
        return result


class _RemoteImplementation:
    """Marker stored in the executor's implementation table: the tool runs in the sandbox."""

    def __call__(self, *_args: Any, **_kwargs: Any) -> Any:  # pragma: no cover - never called directly
        raise RuntimeError("sandboxed tools are dispatched by SandboxToolExecutor")


_REMOTE = _RemoteImplementation()


class SandboxToolExecutor(ToolExecutor):
    """The normal pipeline (policy → permission → validation → … → normalisation) with remote dispatch."""

    #: The container hands back a finished database, so a call cannot be tried and undone.
    can_rehearse = False

    def __init__(self, registry: Any, remote: Any, *, implemented: Iterable[str] | None = None, **options: Any) -> None:
        names = list(implemented) if implemented is not None else registry.names()
        super().__init__(registry, dict.fromkeys(names, _REMOTE), **options)
        self._remote = remote

    def _dispatch(self, tool: ToolDefinition, implementation: Any, arguments: dict[str, Any], ctx: ToolContext) -> Any:
        return self._remote(tool, arguments, ctx)


class SandboxEnvironment(Environment):
    """An :class:`Environment` whose package code runs in sandbox containers."""

    def __init__(self, *, sandbox: SandboxGym, **options: Any) -> None:
        super().__init__(**options)
        self.sandbox = sandbox

    # ------------------------------------------------------------------ plumbing
    def _context_payload(self, step_index: int | None = None) -> dict[str, Any]:
        status = self._status
        assert status is not None and self._principal is not None
        return {
            "initial_time": status.initial_time.isoformat(),
            "advance_seconds": status.time_advance_per_step_seconds,
            "step_index": status.step_index if step_index is None else step_index,
            "principal": self._principal.to_dict(),
            "seed": status.seed,
            "limits": self.package.manifest.limits.model_dump(mode="json"),
        }

    def _build_executor(self) -> None:
        assert self._status is not None
        config = self._status.config
        self._executor = SandboxToolExecutor(
            self.package.registry,
            self._remote_tool,
            limits=self.package.manifest.limits,
            policy=config.tool_policy,
            validate_outputs=config.validate_outputs,
        )

    def _bookkeeping(self) -> dict[str, list[dict[str, Any]]]:
        """The platform-owned tables, read before untrusted code gets a copy of the database."""
        db = self.db
        return {table: db.query(f"SELECT * FROM {table}") for table in (META_TABLE, STEPS_TABLE) if db.has_table(table)}

    def _install_database(self, data: bytes, bookkeeping: dict[str, list[dict[str, Any]]]) -> None:
        """Replace the instance database with the one returned by the container.

        The bookkeeping tables are dropped and rebuilt from the copy taken before the call, so package
        code cannot alter the step log or the episode status (nor leave triggers on those tables).
        """
        check_database_bytes(data)
        tmp = self.db_path.with_name(f".{self.db_path.name}.{uuid.uuid4().hex}.incoming")
        try:
            tmp.write_bytes(data)
            problems = integrity_problems(tmp)
            structural = [problem for problem in problems if not problem.startswith("foreign key violation") and not problem.startswith("… and")]
            if structural:
                raise SandboxError("bad_response", "the database returned by the sandbox is corrupt: " + "; ".join(structural[:3]))
            raw = sqlite3.connect(tmp)
            try:
                raw.execute("PRAGMA trusted_schema = OFF")
                for table in (META_TABLE, STEPS_TABLE):
                    raw.execute(f"DROP TABLE IF EXISTS {table}")
                raw.commit()
            finally:
                raw.close()
            with sqlite_session(tmp) as db:
                with db.transaction():
                    ensure_internal_tables(db)
                    for table, rows in bookkeeping.items():
                        for row in rows:
                            db.insert(table, row)
            self.release()
            _replace(tmp, self.db_path)
        finally:
            tmp.unlink(missing_ok=True)

    # ------------------------------------------------------------------ remote code
    def _run_init_hook(self) -> dict[str, Any]:
        if not self.package.manifest.environment.init_script:
            return {}
        bookkeeping = self._bookkeeping()
        self.release()
        try:
            new_database, info = self.sandbox.init_hook(self.db_path.read_bytes(), self._context_payload())
        except SandboxHookError as exc:
            from .environment import EpisodeConfigError

            raise EpisodeConfigError(f"the gym's reset hook failed: {exc}") from exc
        if new_database is not None:
            self._install_database(new_database, bookkeeping)
        return info

    def _remote_tool(self, tool: ToolDefinition, arguments: dict[str, Any], ctx: ToolContext) -> Any:
        bookkeeping = {} if tool.read_only else self._bookkeeping()
        self.release()
        response = self.sandbox.call_tool(
            self.db_path.read_bytes(), tool.name, arguments, self._context_payload(ctx.step_index), read_only=tool.read_only
        )
        events = response.get("events")
        if isinstance(events, list):
            ctx.events.extend(event for event in events[:200] if isinstance(event, dict))
        outcome = response.get("outcome")
        if outcome == "tool_error":
            error = response.get("error") or {}
            details = error.get("details")
            raise ToolError(str(error.get("code") or "INTERNAL_ERROR"), str(error.get("message") or ""), details if isinstance(details, dict) else {})
        if outcome != "ok":
            raise SandboxToolCrash(str(response.get("failure") or "the tool crashed")[:2000])
        if not tool.read_only and response.get("db"):
            self._install_database(decode(response["db"]), bookkeeping)
        return response.get("result")


def install_template(manager: Any, package: GymPackage, transport: SandboxTransport, *, force: bool = False, data: bytes | None = None) -> Path:
    """Build an untrusted gym's template in the sandbox and store it where the manager expects it."""
    dest: Path = manager.package_template_dest(package)
    if dest.exists() and not force:
        return dest
    if data is None:
        data = SandboxGym(transport, package).build_template()
    check_database_bytes(data)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{uuid.uuid4().hex}.incoming")
    try:
        tmp.write_bytes(data)
        problems = integrity_problems(tmp)
        if problems:
            raise GymPackageError(["the template built in the sandbox failed integrity checks", *problems])
        if force:
            dest.unlink(missing_ok=True)
        _replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    return dest


def sandbox_env_factory(transport: SandboxTransport) -> Any:
    """``EnvManager(sandbox_env_factory=…)`` hook: environments for untrusted packages."""

    def factory(manager: Any, package: GymPackage, instance_id: str) -> SandboxEnvironment:
        # Instances of an uploaded gym need its template; build it on first use.
        install_template(manager, package, transport)
        return SandboxEnvironment(
            sandbox=SandboxGym(transport, package),
            package=package,
            db_path=manager.db_path(instance_id),
            store=manager.store,
            resolve_source=manager.resolve_source,
            instance_id=instance_id,
        )

    return factory
