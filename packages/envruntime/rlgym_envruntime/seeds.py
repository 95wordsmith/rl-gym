"""Seed databases of a gym: the ones its package ships plus the ones added at runtime.

A *seed database* is a named starting state. Every seed of a gym is loaded into the gym's one schema,
so tools, tasks and verifiers work on all of them. Adding one is "upload a file that fits the schema":

* a ``.sql`` script of ``INSERT`` statements (what the gym's own seeds are), or
* a SQLite file whose tables and columns match (its rows are copied into the gym's schema).

Uploaded seeds live under ``<data_dir>/gym_seeds/<gym_id>/`` next to a small ``catalog.json``, so the
API, the worker and the command line all see the same list without a platform database.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from rlgym_core import SEED_ID_PATTERN, ActingPrincipal, parse_iso, to_iso, utcnow

from .diff import describe_schema
from .package import GymPackage, GymPackageError
from .sqlite_backend import SeedSource, build_template, file_fingerprint, sqlite_session

CATALOG_FILE = "catalog.json"
_SEED_ID = re.compile(SEED_ID_PATTERN)
_lock = threading.Lock()


class SeedNotFound(KeyError):
    def __init__(self, gym_id: str, seed_id: str) -> None:
        self.gym_id = gym_id
        self.seed_id = seed_id
        super().__init__(f"gym {gym_id!r} has no seed database {seed_id!r}")

    def __str__(self) -> str:
        return self.args[0]


class SeedRejected(Exception):
    """An upload does not fit the gym. ``problems`` says why, ``notes`` what was tolerated."""

    def __init__(self, problems: list[str], notes: list[str] | None = None) -> None:
        self.problems = list(problems)
        self.notes = list(notes or [])
        super().__init__("; ".join(self.problems))


@dataclass
class SeedCheck:
    """Result of fitting a candidate seed to a gym's schema."""

    compatible: bool
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    tables: dict[str, int] = field(default_factory=dict)
    total_rows: int = 0
    principal: dict[str, Any] | None = None
    size_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "compatible": self.compatible,
            "problems": self.problems,
            "notes": self.notes,
            "tables": self.tables,
            "table_count": len(self.tables),
            "total_rows": self.total_rows,
            "principal": self.principal,
            "size_bytes": self.size_bytes,
        }


def slugify_seed_id(text: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", text.strip()).strip("_-")[:60]
    return slug or f"seed_{uuid.uuid4().hex[:8]}"


def sniff_kind(path: Path) -> str:
    """``"sqlite"`` for a SQLite file, otherwise ``"sql"`` (a text script)."""
    with open(path, "rb") as handle:
        return "sqlite" if handle.read(16) == b"SQLite format 3\x00" else "sql"


def check_seed(package: GymPackage, seed: SeedSource, *, max_bytes: int | None = None, work_dir: Path | None = None) -> SeedCheck:
    """Build ``seed`` into a throwaway database and report whether it fits ``package``.

    Fitting means: every statement loads into the gym's schema, all foreign keys hold, and a user to
    act as can be found. Nothing is registered and nothing is kept.
    """
    from .environment import EpisodeConfigError, principal_summary, resolve_principal

    notes: list[str] = []
    with tempfile.TemporaryDirectory(prefix="seedcheck-", dir=work_dir, ignore_cleanup_errors=True) as tmp:
        dest = Path(tmp) / "candidate.sqlite"
        try:
            build_template(package, dest, seed, max_bytes=max_bytes, notes=notes)
        except GymPackageError as exc:
            return SeedCheck(compatible=False, problems=exc.problems, notes=notes)
        problems: list[str] = []
        with sqlite_session(dest, read_only=True) as db:
            schema = describe_schema(db, with_counts=True)
            tables = {table.name: int(table.row_count or 0) for table in schema.tables}
            principal: dict[str, Any] | None = None
            try:
                principal = principal_summary(resolve_principal(db, package.manifest, seed_default=seed.acting_principal))
            except EpisodeConfigError as exc:
                problems.append(f"no user to act as: {exc}")
        total = sum(tables.values())
        if total == 0:
            problems.append("the seed contains no rows for any table of this gym")
        empty_required = [name for name in package.manifest.database.required_tables if tables.get(name, 0) == 0]
        if empty_required and total:
            notes.append(f"required table(s) without rows: {', '.join(empty_required)}")
        return SeedCheck(
            compatible=not problems,
            problems=problems,
            notes=notes,
            tables=tables,
            total_rows=total,
            principal=principal,
            size_bytes=dest.stat().st_size,
        )


class SeedCatalog:
    """Every seed database of every gym: package seeds plus uploads kept in the data directory."""

    def __init__(self, data_dir: str | Path) -> None:
        self.root = Path(data_dir) / "gym_seeds"

    # ------------------------------------------------------------------ storage
    def _dir(self, gym_id: str) -> Path:
        return self.root / gym_id

    def _read(self, gym_id: str) -> dict[str, Any]:
        file = self._dir(gym_id) / CATALOG_FILE
        if not file.is_file():
            return {"default": None, "uploaded": {}}
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {"default": None, "uploaded": {}}
        data.setdefault("default", None)
        data.setdefault("uploaded", {})
        return data

    def _write(self, gym_id: str, data: dict[str, Any]) -> None:
        directory = self._dir(gym_id)
        directory.mkdir(parents=True, exist_ok=True)
        tmp = directory / f".{CATALOG_FILE}.{uuid.uuid4().hex}.tmp"
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp, directory / CATALOG_FILE)

    # ------------------------------------------------------------------ reading
    def _uploaded(self, gym_id: str, seed_id: str, record: dict[str, Any]) -> SeedSource:
        principal = record.get("acting_principal")
        moment = record.get("initial_time")
        return SeedSource(
            id=seed_id,
            name=record.get("name") or seed_id,
            description=record.get("description") or "",
            kind=record.get("kind") or "sql",
            path=self._dir(gym_id) / record["file"],
            origin="uploaded",
            initial_time=parse_iso(moment) if moment else None,
            acting_principal=ActingPrincipal(**principal) if principal else None,
            source=dict(record.get("source") or {}),
            created_at=record.get("created_at"),
            created_by=record.get("created_by"),
            fingerprint=record.get("sha256") or "",
        )

    def list(self, package: GymPackage) -> list[SeedSource]:
        """Package seeds (in manifest order) followed by uploads (oldest first); exactly one is default."""
        data = self._read(package.id)
        seeds = [SeedSource.from_spec(package, spec) for spec in package.manifest.database.seed_databases()]
        uploads = sorted(data["uploaded"].items(), key=lambda item: (item[1].get("created_at") or "", item[0]))
        seeds += [self._uploaded(package.id, seed_id, record) for seed_id, record in uploads]
        chosen = data.get("default")
        if not any(seed.id == chosen for seed in seeds):
            chosen = package.manifest.database.default_seed().id
        for seed in seeds:
            seed.default = seed.id == chosen
        return seeds

    def get(self, package: GymPackage, seed_id: str | None = None) -> SeedSource:
        """One seed by id; ``None`` means the gym's current default."""
        seeds = self.list(package)
        for seed in seeds:
            if (seed_id is None and seed.default) or seed.id == seed_id:
                return seed
        raise SeedNotFound(package.id, seed_id or "(default)")

    def default_id(self, package: GymPackage) -> str:
        return self.get(package).id

    # ------------------------------------------------------------------ context (who the agent acts as)
    def context_default(self, package: GymPackage, seed_id: str | None) -> ActingPrincipal | None:
        """The acting user and context values configured for one seed database (``None`` = not configured)."""
        record = (self._read(package.id).get("context") or {}).get(seed_id or "")
        if not record:
            return None
        try:
            return ActingPrincipal(**record)
        except (TypeError, ValueError):
            return None

    def set_context_default(self, package: GymPackage, seed_id: str, principal: ActingPrincipal | None) -> None:
        """Configure (or with ``None`` clear) who episodes on one seed database act as by default."""
        with _lock:
            self.get(package, seed_id)
            data = self._read(package.id)
            configured = dict(data.get("context") or {})
            if principal is None:
                configured.pop(seed_id, None)
            else:
                configured[seed_id] = principal.model_dump(mode="json", exclude={"fallback_query"})
            data["context"] = configured
            self._write(package.id, data)

    # ------------------------------------------------------------------ changing
    def set_default(self, package: GymPackage, seed_id: str | None) -> SeedSource:
        """Choose which seed ``gym_default`` means (``None`` restores the package's own default)."""
        with _lock:
            if seed_id is not None:
                self.get(package, seed_id)
            data = self._read(package.id)
            data["default"] = seed_id
            self._write(package.id, data)
        return self.get(package)

    def add(
        self,
        package: GymPackage,
        source_file: Path,
        *,
        seed_id: str | None = None,
        name: str = "",
        description: str = "",
        initial_time: datetime | None = None,
        acting_principal: ActingPrincipal | None = None,
        created_by: str | None = None,
        max_bytes: int | None = None,
        source: dict[str, str] | None = None,
    ) -> tuple[SeedSource, SeedCheck]:
        """Register an uploaded seed after checking that it fits the gym's schema.

        Raises :class:`SeedRejected` (nothing is stored) when it does not.
        """
        source_file = Path(source_file)
        seed_id = seed_id or slugify_seed_id(name or source_file.stem)
        if not _SEED_ID.fullmatch(seed_id):
            raise SeedRejected([f"{seed_id!r} is not a valid seed id (letters, digits, '_' and '-', at most 80 characters)"])
        kind = sniff_kind(source_file)
        with _lock:
            if any(seed.id == seed_id for seed in self.list(package)):
                raise SeedRejected([f"this gym already has a seed database called {seed_id!r}"])
            candidate = SeedSource(
                id=seed_id,
                name=name.strip() or seed_id,
                description=description.strip(),
                kind=kind,
                path=source_file,
                origin="uploaded",
                initial_time=initial_time,
                acting_principal=acting_principal,
                source=dict(source or {}),
                fingerprint=file_fingerprint(source_file),
            )
            check = check_seed(package, candidate, max_bytes=max_bytes)
            if not check.compatible:
                raise SeedRejected(check.problems, check.notes)
            directory = self._dir(package.id)
            directory.mkdir(parents=True, exist_ok=True)
            stored = f"{seed_id}.{'sqlite' if kind == 'sqlite' else 'sql'}"
            shutil.copyfile(source_file, directory / stored)
            data = self._read(package.id)
            data["uploaded"][seed_id] = {
                "name": candidate.name,
                "description": candidate.description,
                "file": stored,
                "kind": kind,
                "sha256": candidate.fingerprint,
                "initial_time": to_iso(initial_time) if initial_time else None,
                "acting_principal": acting_principal.model_dump() if acting_principal else None,
                "source": candidate.source,
                "created_at": to_iso(utcnow()),
                "created_by": created_by,
                "checked_against": package.ref,
                "total_rows": check.total_rows,
            }
            self._write(package.id, data)
        return self.get(package, seed_id), check

    def remove(self, package: GymPackage, seed_id: str) -> SeedSource:
        """Delete an uploaded seed (package seeds belong to the package and cannot be removed)."""
        with _lock:
            seed = self.get(package, seed_id)
            if seed.origin != "uploaded":
                raise SeedRejected([f"{seed_id!r} is shipped with the gym package and cannot be deleted"])
            data = self._read(package.id)
            record = data["uploaded"].pop(seed_id, None)
            if data.get("default") == seed_id:
                data["default"] = None
            (data.get("context") or {}).pop(seed_id, None)
            self._write(package.id, data)
            if record and record.get("file"):
                (self._dir(package.id) / record["file"]).unlink(missing_ok=True)
        return seed
