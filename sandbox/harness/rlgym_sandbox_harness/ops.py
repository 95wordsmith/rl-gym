"""Sandbox operations. Everything here runs inside the container, next to untrusted package code.

The container is the trust boundary (no network, no mounts, read-only root, non-root user): inside it the
uploaded package is loaded as "trusted" because there is nothing here worth protecting. The platform never
believes anything but *data* coming back from these operations, and re-validates that data.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from rlgym_core import GymLimits
from rlgym_core.common import _json_default
from rlgym_envruntime import EnvManager, GymPackage, GymPackageError, GymRegistry, build_template, open_sqlite
from rlgym_sdk import FrozenClock, Principal, ToolContext, ToolError
from rlgym_sdk.verifier import normalize_verifier_return

WORK = Path(os.environ.get("RLGYM_SANDBOX_WORKDIR", "/work"))
_MAX_TEXT = 4000


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, default=_json_default))


def _encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _describe(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"[:_MAX_TEXT]


def _load_package(request: dict[str, Any]) -> GymPackage:
    root = WORK / "package"
    root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(request["package"]))) as archive:
        for info in archive.infolist():
            target = (root / info.filename).resolve()
            if not target.is_relative_to(root.resolve()):
                raise ValueError(f"archive entry escapes the package directory: {info.filename!r}")
        archive.extractall(root)
    return GymPackage.load(root, trusted=True)


def _write_db(name: str, encoded: str) -> Path:
    path = WORK / name
    path.write_bytes(base64.b64decode(encoded))
    return path


def _context(payload: dict[str, Any], db: Any) -> ToolContext:
    clock = FrozenClock(datetime.fromisoformat(payload["initial_time"]), int(payload.get("advance_seconds", 1)), int(payload.get("step_index", 0)))
    return ToolContext(
        db=db,
        clock=clock,
        principal=Principal.from_dict(payload["principal"]),
        seed=int(payload.get("seed", 0)),
        limits=GymLimits.model_validate(payload.get("limits") or {}),
    )


# --------------------------------------------------------------------------- operations
def ping(_request: dict[str, Any]) -> dict[str, Any]:
    import platform
    import sys

    return {"ok": True, "python": platform.python_version(), "uid": os.getuid() if hasattr(os, "getuid") else None, "argv": sys.argv[:1]}


def discover(request: dict[str, Any]) -> dict[str, Any]:
    package = _load_package(request)
    names = package.registry.names()
    import_error = None
    implemented: list[str] = []
    try:
        implemented = sorted(package.load_implementations())
    except Exception as exc:  # noqa: BLE001 - reported to the gym author
        import_error = _describe(exc)
    init_hook = False
    try:
        module = package.load_init_module()
        init_hook = callable(getattr(module, "on_reset", None)) if module is not None else False
    except Exception as exc:  # noqa: BLE001
        import_error = import_error or _describe(exc)
    return {
        "ok": True,
        "implemented": implemented,
        "missing": [name for name in names if name not in implemented],
        "import_error": import_error,
        "has_init_hook": init_hook,
    }


def build(request: dict[str, Any]) -> dict[str, Any]:
    package = _load_package(request)
    dest = WORK / "template.sqlite"
    try:
        build_template(package, dest)
    except GymPackageError as exc:
        return {"ok": True, "problems": [str(problem)[:_MAX_TEXT] for problem in exc.problems]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": True, "problems": [_describe(exc)]}
    return {"ok": True, "db": _encode(dest.read_bytes())}


def init_hook(request: dict[str, Any]) -> dict[str, Any]:
    package = _load_package(request)
    path = _write_db("state.sqlite", request["db"])
    try:
        module = package.load_init_module()
    except Exception as exc:  # noqa: BLE001
        return {"ok": True, "failure": _describe(exc)}
    hook = getattr(module, "on_reset", None) if module is not None else None
    if not callable(hook):
        return {"ok": True, "info": {}}
    handle = open_sqlite(path)
    try:
        ctx = _context(request["context"], handle.db)
        try:
            with handle.db.transaction():
                result = hook(ctx)
        except Exception as exc:  # noqa: BLE001
            return {"ok": True, "failure": _describe(exc)}
    finally:
        handle.close()
    return {"ok": True, "db": _encode(path.read_bytes()), "info": _json_safe(result) if isinstance(result, dict) else {}}


def call_tool(request: dict[str, Any]) -> dict[str, Any]:
    package = _load_package(request)
    name = request["tool"]
    read_only = bool(request.get("read_only"))
    try:
        implementation = package.load_implementations().get(name)
    except Exception as exc:  # noqa: BLE001
        return {"ok": True, "outcome": "crash", "failure": _describe(exc), "events": []}
    if implementation is None:
        return {"ok": True, "outcome": "crash", "failure": f"{name}: no implementation found", "events": []}
    path = _write_db("state.sqlite", request["db"])
    handle = open_sqlite(path)
    ctx = _context(request["context"], handle.db)
    try:
        try:
            with handle.db.transaction():
                if read_only:
                    with handle.db.query_only():
                        raw = implementation(ctx, **request.get("arguments", {}))
                else:
                    raw = implementation(ctx, **request.get("arguments", {}))
            result = _json_safe(raw)
        except ToolError as exc:
            return {
                "ok": True,
                "outcome": "tool_error",
                "error": {"code": exc.code, "message": exc.message, "details": _json_safe(exc.details)},
                "events": _json_safe(ctx.events),
            }
        except Exception as exc:  # noqa: BLE001 - the platform turns this into INTERNAL_ERROR + a gym-bug note
            return {"ok": True, "outcome": "crash", "failure": _describe(exc), "events": _json_safe(ctx.events)}
    finally:
        handle.close()
    response: dict[str, Any] = {"ok": True, "outcome": "ok", "result": result, "events": _json_safe(ctx.events)}
    if not read_only:
        response["db"] = _encode(path.read_bytes())
    return response


def _run_verifier_code(code: str, entrypoint: str, initial_path: Path, final_path: Path, trajectory: Any, task: Any) -> dict[str, Any]:
    namespace: dict[str, Any] = {"__name__": "rlgym_verifier"}
    exec(compile(code, "<verifier>", "exec"), namespace)  # noqa: S102 - this is the sandbox; running this code is its job
    function = namespace.get(entrypoint)
    if not callable(function):
        raise TypeError(f"the verifier does not define a function named {entrypoint!r}")
    initial = open_sqlite(initial_path, read_only=True)
    try:
        final = open_sqlite(final_path, read_only=True)
        try:
            return _json_safe(normalize_verifier_return(function(initial.db, final.db, trajectory, task)))
        finally:
            final.close()
    finally:
        initial.close()


def run_verifier(request: dict[str, Any]) -> dict[str, Any]:
    initial = _write_db("initial.sqlite", request["initial_db"])
    final = _write_db("final.sqlite", request["final_db"])
    try:
        result = _run_verifier_code(request["code"], request.get("entrypoint") or "verify", initial, final, request.get("trajectory") or [], request.get("task") or {})
    except Exception as exc:  # noqa: BLE001 - a crashing verifier is a verifier *error*, reported as such
        return {"ok": True, "failure": _describe(exc)}
    return {"ok": True, "result": result}


class InProcessPythonRunner:
    """Python verifiers of a package validated inside the container run right here."""

    def run_verifier(
        self, *, code: str, entrypoint: str, initial_db_path: str, final_db_path: str, trajectory: list[dict[str, Any]], task: dict[str, Any], timeout_seconds: float
    ) -> dict[str, Any]:
        return _run_verifier_code(code, entrypoint, Path(initial_db_path), Path(final_db_path), trajectory, task)


def validate_gym(request: dict[str, Any]) -> dict[str, Any]:
    from rlgym_agent.gymcheck import validate_gym as run_validation

    package = _load_package(request)
    registry = GymRegistry(None, None)
    registry.add(package)
    manager = EnvManager(WORK / "data", registry)
    if request.get("template"):
        # A database chosen during registration replaces the package's own schema + seed.
        preset = manager.template_dest(package)
        preset.parent.mkdir(parents=True, exist_ok=True)
        preset.write_bytes(base64.b64decode(request["template"]))
    report = asyncio.run(run_validation(package, manager, python_runner=InProcessPythonRunner(), strict=bool(request.get("strict"))))
    template = manager.template_dest(package)
    return {
        "ok": True,
        "report": report.model_dump(mode="json"),
        "template": _encode(template.read_bytes()) if template.is_file() else None,
    }


OPERATIONS = {
    "ping": ping,
    "discover": discover,
    "build_template": build,
    "init_hook": init_hook,
    "call_tool": call_tool,
    "run_verifier": run_verifier,
    "validate_gym": validate_gym,
}
