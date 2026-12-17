"""Gym package loading (spec §4.1, §18). Built-in and uploaded gyms share this format."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any

from pydantic import ValidationError
from rlgym_core import GymManifest, GymView, TaskDefinition, ToolsFile, content_hash
from rlgym_core.verifiers import Verifier
from rlgym_toolexec import ToolRegistry

MANIFEST_NAME = "gym.json"
_SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache", ".ruff_cache", "node_modules", ".venv"}
_SKIP_SUFFIXES = {".pyc", ".pyo"}
#: The system message that new tasks and chats for this gym start from (optional). It is advice for people: an
#: episode only ever sees the text stored in its own task or chat. So it does not count towards the package hash,
#: and rewording it neither invalidates validated tasks nor blocks exact re-runs (D-67).
SYSTEM_MESSAGE_FILE = "environment/system_message.md"


class GymPackageError(Exception):
    """The package is malformed. ``problems`` lists every issue found."""

    def __init__(self, problems: list[str] | str) -> None:
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


class UntrustedPackageError(RuntimeError):
    """Code of an untrusted (uploaded) package may only be executed inside the sandbox."""


def _format_validation_error(prefix: str, exc: ValidationError) -> list[str]:
    return [f"{prefix}: {'.'.join(str(p) for p in err['loc']) or '(root)'}: {err['msg']}" for err in exc.errors()]


def iter_package_files(root: Path):
    """Yield ``(posix_relative_path, absolute_path)`` for every file that belongs to the package."""
    # Sort by the path components themselves: comparing ``Path`` objects is case-insensitive on Windows,
    # which would give the same package a different file order (and hash) than on Linux.
    for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).parts):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in _SKIP_DIRS for part in rel.parts) or path.suffix in _SKIP_SUFFIXES:
            continue
        yield rel.as_posix(), path


def compute_package_hash(root: Path) -> str:
    """The identity of everything that can influence an episode."""
    digest = hashlib.sha256()
    for rel, path in iter_package_files(root):
        if rel == SYSTEM_MESSAGE_FILE:
            continue
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        # Normalise line endings so the hash is identical on Windows and Linux checkouts.
        digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


@dataclass
class GymPackage:
    root: Path
    manifest: GymManifest
    tools_file: ToolsFile
    manifest_hash: str
    package_hash: str
    #: Trusted packages (built-in) may be imported in-process; untrusted ones only in the sandbox.
    trusted: bool = False
    _module_cache: dict[str, ModuleType] = field(default_factory=dict, repr=False, compare=False)

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, root: str | Path, *, trusted: bool = False) -> GymPackage:
        root = Path(root).resolve()
        problems: list[str] = []
        manifest_path = root / MANIFEST_NAME
        if not manifest_path.is_file():
            raise GymPackageError(f"{MANIFEST_NAME} not found in package root")
        try:
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise GymPackageError(f"{MANIFEST_NAME} is not valid JSON: {exc}") from exc
        try:
            manifest = GymManifest.model_validate(manifest_data)
        except ValidationError as exc:
            raise GymPackageError(_format_validation_error(MANIFEST_NAME, exc)) from exc

        def must_exist(rel: str | None, label: str, *, directory: bool = False) -> None:
            if rel is None:
                return
            target = root / rel
            if directory and not target.is_dir():
                problems.append(f"{label}: directory {rel!r} not found")
            elif not directory and not target.is_file():
                problems.append(f"{label}: file {rel!r} not found")

        must_exist(manifest.runtime.entrypoint, "runtime.entrypoint")
        must_exist(manifest.database.schema_file, "database.schema")
        must_exist(manifest.database.seed, "database.seed")
        for seed in manifest.database.seeds:
            must_exist(seed.file, f"database.seeds[{seed.id}].file")
            if seed.file and not seed.file.endswith((".sql", ".py")):
                problems.append(f"database.seeds[{seed.id}].file must be a .sql script or a .py generator")
        must_exist(manifest.environment.init_script, "environment.init_script")
        must_exist(manifest.environment.instructions, "environment.instructions")
        must_exist(manifest.environment.views, "environment.views")
        must_exist(manifest.tools, "tools")
        if manifest.database.seed and not manifest.database.seed.endswith((".sql", ".py")):
            problems.append("database.seed must be a .sql script or a .py generator")

        tools_file: ToolsFile | None = None
        tools_path = root / manifest.tools
        if tools_path.is_file():
            try:
                tools_file = ToolsFile.model_validate(json.loads(tools_path.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                problems.append(f"{manifest.tools} is not valid JSON: {exc}")
            except ValidationError as exc:
                problems.extend(_format_validation_error(manifest.tools, exc))
        if problems or tools_file is None:
            raise GymPackageError(problems or ["tools file could not be loaded"])

        package = cls(
            root=root,
            manifest=manifest,
            tools_file=tools_file,
            manifest_hash=content_hash(manifest_data),
            package_hash=compute_package_hash(root),
            trusted=trusted,
        )
        schema_problems = package.registry.check_schemas()
        if schema_problems:
            raise GymPackageError(schema_problems)
        return package

    # ------------------------------------------------------------------ files
    def path(self, rel: str) -> Path:
        target = (self.root / PurePosixPath(rel)).resolve()
        if self.root not in target.parents and target != self.root:
            raise GymPackageError(f"path escapes the package: {rel!r}")
        return target

    def read_text(self, rel: str | None, default: str = "") -> str:
        if not rel:
            return default
        target = self.path(rel)
        return target.read_text(encoding="utf-8") if target.is_file() else default

    @property
    def id(self) -> str:
        return self.manifest.id

    @property
    def version(self) -> str:
        return self.manifest.version

    @property
    def ref(self) -> str:
        return self.manifest.ref

    @cached_property
    def registry(self) -> ToolRegistry:
        return ToolRegistry.from_tools_file(self.tools_file)

    @cached_property
    def instructions(self) -> str:
        return self.read_text(self.manifest.environment.instructions).strip()

    @cached_property
    def system_message(self) -> str:
        """The default system message the gym's author wrote (empty if there is none)."""
        path = self.root / SYSTEM_MESSAGE_FILE
        return path.read_text(encoding="utf-8").strip() if path.is_file() else ""

    @cached_property
    def readme(self) -> str:
        return self.read_text(self.manifest.docs)

    @cached_property
    def views(self) -> list[GymView]:
        rel = self.manifest.environment.views
        if not rel:
            return []
        try:
            raw = json.loads(self.read_text(rel, "[]"))
            items = raw.get("views", []) if isinstance(raw, dict) else raw
            return [GymView.model_validate(item) for item in items]
        except (json.JSONDecodeError, UnicodeDecodeError, ValidationError) as exc:
            raise GymPackageError(f"{rel}: {exc}") from exc

    def schema_sql(self) -> str:
        return self.read_text(self.manifest.database.schema_file)

    def migration_files(self) -> list[Path]:
        rel = self.manifest.database.migrations
        if not rel:
            return []
        directory = self.path(rel)
        return sorted(directory.glob("*.sql")) if directory.is_dir() else []

    # ------------------------------------------------------------------ tasks & verifiers
    def oracle_task_files(self) -> list[Path]:
        rel = self.manifest.oracle_tasks
        if not rel:
            return []
        directory = self.path(rel)
        return sorted(directory.glob("*.json")) if directory.is_dir() else []

    def oracle_tasks(self) -> list[TaskDefinition]:
        tasks: list[TaskDefinition] = []
        problems: list[str] = []
        for file in self.oracle_task_files():
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    problems.append(f"{file.name}: a task must be a JSON object")
                    continue
                data.setdefault("gym", {"id": self.id})
                if not isinstance(data["gym"], dict) or data["gym"].get("id") != self.id:
                    problems.append(f"{file.name}: gym.id must be {self.id!r}")
                    continue
                data["gym"]["version"] = self.version
                data.setdefault("benchmark", f"{self.id}-v{self.version.split('.')[0]}")
                task = TaskDefinition.model_validate(data)
                if not task.id:
                    task.id = f"{self.id}.{file.stem}"
                tasks.append(task)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                problems.append(f"{file.name}: invalid JSON: {exc}")
            except ValidationError as exc:
                problems.extend(_format_validation_error(file.name, exc))
        if problems:
            raise GymPackageError(problems)
        return tasks

    def verifier_library(self) -> list[Any]:
        """Reusable verifier definitions shipped in ``verifiers/*.json``."""
        from pydantic import TypeAdapter

        rel = self.manifest.verifiers
        if not rel:
            return []
        directory = self.path(rel)
        if not directory.is_dir():
            return []
        adapter: TypeAdapter[Any] = TypeAdapter(Verifier)
        found: list[Any] = []
        problems: list[str] = []
        for file in sorted(directory.glob("*.json")):
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
                for item in data if isinstance(data, list) else [data]:
                    found.append(adapter.validate_python(item))
            except (json.JSONDecodeError, UnicodeDecodeError, ValidationError) as exc:
                problems.append(f"{rel}{file.name}: {exc}")
        if problems:
            raise GymPackageError(problems)
        return found

    def verifier_source(self, source: str) -> str:
        """Source code of a Python verifier file referenced by ``PythonVerifier.source``."""
        base = self.manifest.verifiers or "verifiers/"
        return self.path(str(PurePosixPath(base) / source)).read_text(encoding="utf-8")

    def tool_case_spec(self) -> dict[str, Any]:
        """``tests/tool_cases.json`` as ``{"state_machine_tools": [...], "cases": [...]}`` — D-20."""
        file = self.root / "tests" / "tool_cases.json"
        if not file.is_file():
            return {"state_machine_tools": [], "cases": []}
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise GymPackageError(f"tests/tool_cases.json is not valid JSON: {exc}") from exc
        if isinstance(data, list):
            return {"state_machine_tools": [], "cases": data}
        if not isinstance(data, dict) or not isinstance(data.get("cases", []), list):
            raise GymPackageError("tests/tool_cases.json must be an object with a 'cases' list")
        return {"state_machine_tools": list(data.get("state_machine_tools") or []), "cases": data.get("cases", [])}

    def tool_cases(self) -> list[dict[str, Any]]:
        """Data-driven tool test cases (``tests/tool_cases.json``) — D-20."""
        return self.tool_case_spec()["cases"]

    # ------------------------------------------------------------------ code (trusted only)
    def _import(self, rel: str, label: str) -> ModuleType:
        if not self.trusted:
            raise UntrustedPackageError(
                f"gym {self.ref} is untrusted: its code may only run inside the sandbox ({label})"
            )
        if rel in self._module_cache:
            return self._module_cache[rel]
        path = self.path(rel)
        module_name = f"rlgym_gympkg_{self.id}_{self.package_hash[:12]}_{label}"
        search = [str(path.parent)] if path.name == "__init__.py" else None
        spec = importlib.util.spec_from_file_location(module_name, path, submodule_search_locations=search)
        if spec is None or spec.loader is None:
            raise GymPackageError(f"cannot import {rel!r}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception as exc:
            sys.modules.pop(module_name, None)
            raise GymPackageError(f"importing {rel!r} failed: {type(exc).__name__}: {exc}") from exc
        self._module_cache[rel] = module
        return module

    def load_implementations(self) -> dict[str, Callable[..., Any]]:
        """Import the entrypoint and map tool name → callable (missing tools are simply absent)."""
        module = self._import(self.manifest.runtime.entrypoint, "tools")
        explicit = getattr(module, "TOOLS", None)
        found: dict[str, Callable[..., Any]] = {}
        for tool in self.registry:
            impl = explicit.get(tool.name) if isinstance(explicit, dict) else getattr(module, tool.name, None)
            if callable(impl):
                found[tool.name] = impl
        return found

    def load_init_module(self) -> ModuleType | None:
        rel = self.manifest.environment.init_script
        return self._import(rel, "init") if rel else None

    def load_seed_module(self, rel: str | None = None) -> ModuleType | None:
        """Import a ``.py`` seed generator (default: the package's default seed)."""
        rel = rel if rel is not None else self.manifest.database.default_seed().file
        if not rel or not rel.endswith(".py"):
            return None
        label = "seed_" + "".join(ch if ch.isalnum() else "_" for ch in rel)
        return self._import(rel, label)

    # ------------------------------------------------------------------ transport
    def to_zip_bytes(self) -> bytes:
        """Deterministic ZIP of the package (used to ship it into the sandbox)."""
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for rel, path in iter_package_files(self.root):
                info = zipfile.ZipInfo(rel, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                archive.writestr(info, path.read_bytes())
        return buffer.getvalue()

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "version": self.version,
            "name": self.manifest.name,
            "manifest_hash": self.manifest_hash,
            "package_hash": self.package_hash,
            "trusted": self.trusted,
            "tools": self.registry.names(),
        }
