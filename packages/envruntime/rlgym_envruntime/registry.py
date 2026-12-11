"""Discovery of gym packages: built-in (trusted) and installed uploads (untrusted)."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from .package import MANIFEST_NAME, GymPackage, GymPackageError

logger = logging.getLogger("rlgym.envruntime")


class GymNotFound(KeyError):
    def __init__(self, gym_id: str, version: str | None = None) -> None:
        self.gym_id = gym_id
        self.version = version
        super().__init__(f"gym {gym_id}@{version or 'latest'} is not registered")

    def __str__(self) -> str:
        return self.args[0]


def version_key(version: str) -> tuple:
    core = version.split("+", 1)[0].split("-", 1)[0]
    parts = []
    for part in core.split("."):
        parts.append(int(part) if part.isdigit() else 0)
    return (*parts, 0 if "-" in version else 1)


class GymRegistry:
    """In-memory index ``(gym_id, version) → GymPackage``."""

    def __init__(self, builtin_dir: str | Path | None = None, installed_dir: str | Path | None = None) -> None:
        self.builtin_dir = Path(builtin_dir) if builtin_dir else None
        self.installed_dir = Path(installed_dir) if installed_dir else None
        self._packages: dict[tuple[str, str], GymPackage] = {}
        self._lock = threading.Lock()
        self.load_errors: dict[str, list[str]] = {}
        self.refresh()

    def refresh(self) -> None:
        with self._lock:
            packages: dict[tuple[str, str], GymPackage] = {}
            errors: dict[str, list[str]] = {}
            if self.builtin_dir and self.builtin_dir.is_dir():
                for manifest in sorted(self.builtin_dir.glob(f"*/{MANIFEST_NAME}")):
                    self._load_into(packages, errors, manifest.parent, trusted=True)
            if self.installed_dir and self.installed_dir.is_dir():
                for manifest in sorted(self.installed_dir.glob(f"*/*/package/{MANIFEST_NAME}")):
                    self._load_into(packages, errors, manifest.parent, trusted=False)
            self._packages = packages
            self.load_errors = errors

    @staticmethod
    def _load_into(packages: dict, errors: dict, root: Path, *, trusted: bool) -> None:
        try:
            package = GymPackage.load(root, trusted=trusted)
        except GymPackageError as exc:
            logger.error("cannot load gym package at %s: %s", root, exc)
            errors[str(root)] = exc.problems
            return
        packages.setdefault((package.id, package.version), package)

    def add(self, package: GymPackage) -> None:
        with self._lock:
            self._packages[(package.id, package.version)] = package

    def list(self) -> list[GymPackage]:
        return sorted(self._packages.values(), key=lambda p: (p.id, version_key(p.version)))

    def ids(self) -> list[str]:
        return sorted({gym_id for gym_id, _ in self._packages})

    def versions(self, gym_id: str) -> list[str]:
        return sorted((v for g, v in self._packages if g == gym_id), key=version_key)

    def get(self, gym_id: str, version: str | None = None) -> GymPackage:
        if version is None:
            versions = self.versions(gym_id)
            if not versions:
                raise GymNotFound(gym_id)
            version = versions[-1]
        try:
            return self._packages[(gym_id, version)]
        except KeyError:
            raise GymNotFound(gym_id, version) from None

    def has(self, gym_id: str, version: str | None = None) -> bool:
        try:
            self.get(gym_id, version)
            return True
        except GymNotFound:
            return False
