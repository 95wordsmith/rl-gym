"""Environment instances on disk: creation, lookup, deletion and initial-state resolution (spec §5)."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from rlgym_core import InitialStateRef, to_iso, utcnow

from .environment import Environment, EpisodeConfigError, EpisodeEvaluator
from .package import GymPackage, UntrustedPackageError
from .registry import GymRegistry
from .snapshots import SnapshotStore
from .sqlite_backend import ensure_template

INSTANCE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
INSTANCE_FILE = "instance.json"
STATE_FILE = "state.sqlite"

#: Resolve platform-level references (snapshot ids, uploaded databases, previous runs) to a file.
ExternalResolver = Callable[[GymPackage, InitialStateRef], Path | None]
#: Build an environment for an untrusted package (sandbox). ``(manager, package, instance_id) -> env``.
SandboxEnvFactory = Callable[["EnvManager", GymPackage, str], Any]


class InstanceNotFound(KeyError):
    def __str__(self) -> str:
        return f"environment instance {self.args[0]!r} not found"


@dataclass
class InstanceInfo:
    instance_id: str
    gym_id: str
    gym_version: str
    package_hash: str
    kind: str
    created_at: str
    label: str | None = None


class EnvManager:
    def __init__(
        self,
        data_dir: str | Path,
        registry: GymRegistry,
        *,
        external_resolver: ExternalResolver | None = None,
        sandbox_env_factory: SandboxEnvFactory | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.registry = registry
        self.templates_dir = self.data_dir / "templates"
        self.envs_dir = self.data_dir / "envs"
        self.store = SnapshotStore(self.data_dir / "snapshots")
        self.external_resolver = external_resolver
        self.sandbox_env_factory = sandbox_env_factory
        self.envs_dir.mkdir(parents=True, exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ templates & sources
    def template_path(self, package: GymPackage) -> Path:
        if not package.trusted:
            dest = self.templates_dir / package.id / f"{package.version}-{package.package_hash[:16]}.sqlite"
            if not dest.exists():
                raise UntrustedPackageError(
                    f"template for untrusted gym {package.ref} must be built in the sandbox before use"
                )
            return dest
        return ensure_template(package, self.templates_dir)

    def template_dest(self, package: GymPackage) -> Path:
        return self.templates_dir / package.id / f"{package.version}-{package.package_hash[:16]}.sqlite"

    def rebuild_template(self, package: GymPackage) -> Path:
        """Reset a gym's template to its seed (``make reset-gyms``)."""
        dest = self.template_dest(package)
        dest.unlink(missing_ok=True)
        return self.template_path(package)

    def resolve_source(self, package: GymPackage, initial_state: InitialStateRef) -> Path:
        if initial_state.type == "gym_default":
            return self.template_path(package)
        if self.external_resolver is not None:
            resolved = self.external_resolver(package, initial_state)
            if resolved is not None:
                return resolved
        if initial_state.type == "snapshot" and initial_state.snapshot_id and self.store.exists(initial_state.snapshot_id):
            return self.store.require(initial_state.snapshot_id)
        raise EpisodeConfigError(f"cannot resolve initial state {initial_state.model_dump(exclude_none=True)}")

    # ------------------------------------------------------------------ instances
    def instance_dir(self, instance_id: str) -> Path:
        if not INSTANCE_ID_PATTERN.fullmatch(instance_id):  # ``match`` would let ``$`` accept a trailing newline
            raise InstanceNotFound(instance_id)
        return self.envs_dir / instance_id

    def db_path(self, instance_id: str) -> Path:
        return self.instance_dir(instance_id) / STATE_FILE

    def create(
        self,
        gym_id: str,
        version: str | None = None,
        *,
        instance_id: str | None = None,
        kind: str = "adhoc",
        label: str | None = None,
        evaluator: EpisodeEvaluator | None = None,
    ) -> Environment:
        """Create a new, not-yet-reset environment instance."""
        package = self.registry.get(gym_id, version)
        instance_id = instance_id or f"env_{uuid.uuid4().hex[:20]}"
        directory = self.instance_dir(instance_id)
        directory.mkdir(parents=True, exist_ok=False)
        info = InstanceInfo(
            instance_id=instance_id,
            gym_id=package.id,
            gym_version=package.version,
            package_hash=package.package_hash,
            kind=kind,
            created_at=to_iso(utcnow()),
            label=label,
        )
        (directory / INSTANCE_FILE).write_text(json.dumps(asdict(info), indent=2), encoding="utf-8")
        return self._build(package, instance_id, evaluator)

    def _build(self, package: GymPackage, instance_id: str, evaluator: EpisodeEvaluator | None) -> Environment:
        if not package.trusted:
            if self.sandbox_env_factory is None:
                raise UntrustedPackageError(
                    f"gym {package.ref} is untrusted and no sandbox is configured; refusing to run it in-process"
                )
            env = self.sandbox_env_factory(self, package, instance_id)
            env.set_evaluator(evaluator)
            return env
        return Environment(
            package=package,
            db_path=self.db_path(instance_id),
            store=self.store,
            resolve_source=self.resolve_source,
            evaluator=evaluator,
            instance_id=instance_id,
        )

    def info(self, instance_id: str) -> InstanceInfo:
        file = self.instance_dir(instance_id) / INSTANCE_FILE
        if not file.is_file():
            raise InstanceNotFound(instance_id)
        return InstanceInfo(**json.loads(file.read_text(encoding="utf-8")))

    def exists(self, instance_id: str) -> bool:
        try:
            return (self.instance_dir(instance_id) / INSTANCE_FILE).is_file()
        except InstanceNotFound:
            return False

    def open(self, instance_id: str, *, evaluator: EpisodeEvaluator | None = None) -> Environment:
        """Attach to an existing instance (any process may do this)."""
        info = self.info(instance_id)
        package = self.registry.get(info.gym_id, info.gym_version)
        env = self._build(package, instance_id, evaluator)
        if self.db_path(instance_id).is_file():
            env.attach()
        return env

    def delete(self, instance_id: str) -> bool:
        directory = self.instance_dir(instance_id)
        if not directory.is_dir():
            return False
        shutil.rmtree(directory, ignore_errors=False)
        return True

    def list_instances(self) -> list[InstanceInfo]:
        found = []
        for file in sorted(self.envs_dir.glob(f"*/{INSTANCE_FILE}")):
            try:
                found.append(InstanceInfo(**json.loads(file.read_text(encoding="utf-8"))))
            except (json.JSONDecodeError, TypeError):
                continue
        return found
